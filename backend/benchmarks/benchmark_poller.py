"""Reproducible high-concurrency benchmark for API Pulse PollingEngine.

Starts an in-process async HTTP/1.1 target server on 127.0.0.1, registers N
endpoints in an isolated SQLite database, executes R polling rounds using the
real PollingEngine with bounded concurrency and connection pooling, and reports
throughput, P50/P95/P99 latency, CPU, RSS memory, and DB persistence rates.

Usage:
    python benchmarks/benchmark_poller.py --endpoints 100 --rounds 3 --concurrency 50
"""

import argparse
import asyncio
import json
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import psutil
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.security import get_password_hash
from app.db import database
from app.models.models import (
    EndpointStatus,
    HealthCheckLog,
    MonitorEndpoint,
    MonitoringConfig,
    User,
)
from app.services.poller import PollingEngine


def percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    k = (len(sorted_vals) - 1) * (pct / 100.0)
    f = int(k)
    c = min(f + 1, len(sorted_vals) - 1)
    return float(sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f))


async def start_mock_http_server() -> tuple[asyncio.AbstractServer, int]:
    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            await asyncio.wait_for(reader.read(2048), timeout=2.0)
            body = b'{"status":"ok"}'
            resp = (
                b"HTTP/1.1 200 OK\r\n"
                b"Content-Type: application/json\r\n"
                + f"Content-Length: {len(body)}\r\n".encode()
                + b"Connection: keep-alive\r\n\r\n"
                + body
            )
            writer.write(resp)
            await writer.drain()
        except Exception:
            pass
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    server = await asyncio.start_server(handle, "127.0.0.1", 0, backlog=512)
    port = server.sockets[0].getsockname()[1]
    return server, port


async def run_benchmark(num_endpoints: int, rounds: int, concurrency: int) -> dict:
    settings.ALLOW_PRIVATE_MONITORING_URLS = True
    settings.POLLER_CONCURRENCY_LIMIT = concurrency

    tmp_dir = tempfile.mkdtemp(prefix="apipulse_bench_")
    db_path = Path(tmp_dir) / "bench.db"
    bench_engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_path}",
        connect_args={"check_same_thread": False},
        echo=False,
    )
    BenchSession = async_sessionmaker(
        bind=bench_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    database.AsyncSessionLocal = BenchSession

    async with bench_engine.begin() as conn:
        await conn.run_sync(database.Base.metadata.create_all)

    server, port = await start_mock_http_server()
    engine = PollingEngine()
    engine._semaphore = asyncio.Semaphore(concurrency)
    proc = psutil.Process(os.getpid())
    proc.cpu_percent(interval=None)
    mem_before_mb = proc.memory_info().rss / (1024 * 1024)

    try:
        async with BenchSession() as db:
            user = User(
                email="bench@apipulse.local",
                hashed_password=get_password_hash("Benchmark123!"),
                full_name="Benchmark Runner",
                is_active=True,
            )
            db.add(user)
            await db.flush()

            for idx in range(num_endpoints):
                ep = MonitorEndpoint(
                    user_id=user.id,
                    name=f"Bench Endpoint {idx}",
                    url=f"http://127.0.0.1:{port}/health/{idx}",
                    http_method="GET",
                    expected_status_code=200,
                    check_interval_seconds=60,
                    timeout_seconds=5.0,
                    is_active=True,
                    current_status=EndpointStatus.PENDING,
                )
                db.add(ep)
                await db.flush()
                db.add(MonitoringConfig(endpoint_id=ep.id, max_retries=0))
            await db.commit()

        wall_start = time.perf_counter()
        total_dispatched = 0
        for _ in range(rounds):
            total_dispatched += await engine.poll_all_active_endpoints()
        wall_elapsed = time.perf_counter() - wall_start

        cpu_pct = proc.cpu_percent(interval=None)
        mem_after_mb = proc.memory_info().rss / (1024 * 1024)

        async with BenchSession() as db:
            logs = (
                await db.execute(select(HealthCheckLog.response_time_ms, HealthCheckLog.is_success))
            ).all()
            total_rows = (
                await db.execute(select(func.count(HealthCheckLog.id)))
            ).scalar() or 0

        latencies = sorted(float(r[0]) for r in logs if r[0] is not None)
        successes = sum(1 for r in logs if r[1])

        return {
            "monitored_endpoints": num_endpoints,
            "rounds": rounds,
            "concurrency_limit": concurrency,
            "checks_dispatched": total_dispatched,
            "checks_persisted": int(total_rows),
            "checks_succeeded": successes,
            "wall_time_seconds": round(wall_elapsed, 3),
            "throughput_checks_per_sec": round(total_rows / wall_elapsed, 2) if wall_elapsed else 0.0,
            "avg_latency_ms": round(statistics.mean(latencies), 2) if latencies else 0.0,
            "p50_latency_ms": round(percentile(latencies, 50), 2),
            "p95_latency_ms": round(percentile(latencies, 95), 2),
            "p99_latency_ms": round(percentile(latencies, 99), 2),
            "cpu_percent": round(cpu_pct, 1),
            "memory_before_mb": round(mem_before_mb, 2),
            "memory_after_mb": round(mem_after_mb, 2),
            "memory_delta_mb": round(mem_after_mb - mem_before_mb, 2),
            "db_size_kb": round(db_path.stat().st_size / 1024, 1) if db_path.exists() else 0.0,
        }
    finally:
        await engine.close_clients()
        server.close()
        await server.wait_closed()
        await bench_engine.dispose()
        try:
            db_path.unlink(missing_ok=True)
            os.rmdir(tmp_dir)
        except OSError:
            pass


def main() -> None:
    parser = argparse.ArgumentParser(description="API Pulse PollingEngine Benchmark")
    parser.add_argument("--endpoints", type=int, default=100)
    parser.add_argument("--rounds", type=int, default=3)
    parser.add_argument("--concurrency", type=int, default=50)
    args = parser.parse_args()

    report = asyncio.run(run_benchmark(args.endpoints, args.rounds, args.concurrency))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
