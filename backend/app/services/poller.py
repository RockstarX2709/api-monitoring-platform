import asyncio
import logging
import os
import random
import ssl
import time
from collections import deque
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import psutil
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.logging import redact_secrets
from app.core.security import utc_now
from app.db import database
from app.models.models import (
    CircuitState,
    EndpointStatus,
    FailureCategory,
    HealthCheckLog,
    MonitorEndpoint,
    MonitoringConfig,
)
from app.repositories.endpoint_repo import EndpointRepository
from app.services.incident_service import incident_service
from app.services.ssrf_service import (
    SsrfError,
    SsrfSafeNetworkBackend,
    dns_timing_ctx,
    resolve_redirect_url,
    validate_url_syntax,
)
from app.services.websocket_manager import ws_manager

logger = logging.getLogger(__name__)

_TRANSIENT_FAILURE_CATEGORIES = {
    FailureCategory.TIMEOUT,
    FailureCategory.CONNECTION_ERROR,
    FailureCategory.HTTP_5XX,
}


class PollingEngine:
    """
    Production-grade asynchronous API monitoring engine.

    Features:
    - Persistent pooled HTTP clients with SSRF-safe, DNS-rebinding-proof transport
    - Bounded concurrency + per-endpoint lock preventing overlapping checks
    - Individualized per-endpoint scheduling via next_check_at
    - Detailed timing breakdown: DNS, TCP connect, TTFB, total duration
    - Failure classification, transient-only exponential backoff with jitter, circuit breaker
    - Graceful shutdown draining in-flight tasks + periodic data retention cleanup
    """

    def __init__(self) -> None:
        self.is_running: bool = False
        self._scheduler_task: asyncio.Task | None = None
        self._maintenance_task: asyncio.Task | None = None
        self._semaphore = asyncio.Semaphore(settings.POLLER_CONCURRENCY_LIMIT)
        self._endpoint_locks: dict[str, asyncio.Lock] = {}
        self._inflight_tasks: set[asyncio.Task] = set()

        self._client_verified: httpx.AsyncClient | None = None
        self._client_unverified: httpx.AsyncClient | None = None
        self._process = psutil.Process(os.getpid())

        # Worker telemetry
        self.started_at: datetime | None = None
        self.last_heartbeat_at: datetime | None = None
        self.active_checks: int = 0
        self.total_checks_executed: int = 0
        self.total_failures: int = 0
        self._recent_check_timestamps: deque[float] = deque(maxlen=5000)
        self._recent_durations_ms: deque[float] = deque(maxlen=500)

    def _build_client(self, verify_ssl: bool) -> httpx.AsyncClient:
        transport = httpx.AsyncHTTPTransport(
            verify=verify_ssl,
            limits=httpx.Limits(
                max_connections=max(20, settings.POLLER_CONCURRENCY_LIMIT * 2),
                max_keepalive_connections=max(10, settings.POLLER_CONCURRENCY_LIMIT),
                keepalive_expiry=30.0,
            ),
        )
        transport._pool._network_backend = SsrfSafeNetworkBackend()
        return httpx.AsyncClient(
            transport=transport,
            follow_redirects=False,
            headers={"User-Agent": "API-Pulse-Monitor/2.0"},
        )

    def _get_client(self, verify_ssl: bool) -> httpx.AsyncClient:
        if verify_ssl:
            if self._client_verified is None or self._client_verified.is_closed:
                self._client_verified = self._build_client(True)
            return self._client_verified
        if self._client_unverified is None or self._client_unverified.is_closed:
            self._client_unverified = self._build_client(False)
        return self._client_unverified

    async def close_clients(self) -> None:
        if self._client_verified is not None and not self._client_verified.is_closed:
            await self._client_verified.aclose()
            self._client_verified = None
        if self._client_unverified is not None and not self._client_unverified.is_closed:
            await self._client_unverified.aclose()
            self._client_unverified = None

    def _get_endpoint_lock(self, endpoint_id: str) -> asyncio.Lock:
        lock = self._endpoint_locks.get(endpoint_id)
        if lock is None:
            lock = asyncio.Lock()
            self._endpoint_locks[endpoint_id] = lock
        return lock

    @staticmethod
    def _classify_exception(exc: Exception) -> tuple[FailureCategory, str]:
        msg = redact_secrets(str(exc)[:250])
        lower = msg.lower()

        if isinstance(exc, SsrfError) or "ssrf" in lower or "restricted" in lower or "blocked internal" in lower:
            return FailureCategory.SSRF_BLOCKED, msg
        if isinstance(exc, httpx.TimeoutException):
            return FailureCategory.TIMEOUT, f"Request timed out: {msg}"
        if "dns" in lower or "gaierror" in lower or "name or service not known" in lower or "nodename nor servname" in lower:
            return FailureCategory.DNS_FAILURE, f"DNS resolution failed: {msg}"
        if isinstance(exc, ssl.SSLError) or "ssl" in lower or "tls" in lower or "certificate" in lower:
            return FailureCategory.TLS_ERROR, f"TLS handshake/certificate failed: {msg}"
        if isinstance(exc, (httpx.ConnectError, httpx.RemoteProtocolError, httpx.NetworkError)):
            return FailureCategory.CONNECTION_ERROR, f"Connection failed: {msg}"
        return FailureCategory.UNKNOWN, f"Request failed: {msg}"

    @staticmethod
    def _classify_status(status_code: int, expected_status: int) -> tuple[bool, FailureCategory, str | None]:
        if status_code == expected_status:
            return True, FailureCategory.NONE, None
        if 500 <= status_code <= 599:
            return False, FailureCategory.HTTP_5XX, f"Expected HTTP {expected_status}, received {status_code}"
        if 400 <= status_code <= 499:
            return False, FailureCategory.HTTP_4XX, f"Expected HTTP {expected_status}, received {status_code}"
        return False, FailureCategory.UNEXPECTED_STATUS, f"Expected HTTP {expected_status}, received {status_code}"

    async def _execute_single_attempt(
        self,
        endpoint: MonitorEndpoint,
        cfg: MonitoringConfig,
    ) -> dict[str, Any]:
        client = self._get_client(cfg.verify_ssl)
        headers = EndpointRepository.parse_headers(endpoint) or {}
        method = endpoint.http_method.upper()
        timeout = httpx.Timeout(endpoint.timeout_seconds, connect=min(5.0, endpoint.timeout_seconds))

        current_url = endpoint.url
        redirects_remaining = cfg.max_redirects if cfg.follow_redirects else 0

        timing_bag: dict[str, Any] = {}
        token = dns_timing_ctx.set(timing_bag)
        overall_start = time.perf_counter()

        try:
            current_url = validate_url_syntax(current_url)
            while True:
                req_start = time.perf_counter()
                ttfb_ms: float | None = None

                async def trace_cb(
                    event_name: str, info: dict, _req_start: float = req_start
                ) -> None:
                    nonlocal ttfb_ms
                    if event_name == "http11.receive_response_headers.complete" and ttfb_ms is None:
                        ttfb_ms = round((time.perf_counter() - _req_start) * 1000.0, 2)

                response = await client.request(
                    method=method,
                    url=current_url,
                    headers=headers,
                    content=endpoint.request_body if method in ("POST", "PUT", "PATCH") else None,
                    timeout=timeout,
                    extensions={"trace": trace_cb},
                )

                # Safe manual redirect handling with SSRF re-validation on every hop
                if response.is_redirect and response.headers.get("location"):
                    if not cfg.follow_redirects:
                        elapsed_ms = round((time.perf_counter() - overall_start) * 1000.0, 2)
                        is_ok, category, err = self._classify_status(
                            response.status_code, endpoint.expected_status_code
                        )
                        return {
                            "status_code": response.status_code,
                            "response_time_ms": elapsed_ms,
                            "dns_time_ms": timing_bag.get("dns_time_ms"),
                            "connect_time_ms": timing_bag.get("connect_time_ms"),
                            "ttfb_ms": ttfb_ms if ttfb_ms is not None else elapsed_ms,
                            "resolved_ip": timing_bag.get("resolved_ip"),
                            "is_success": is_ok,
                            "failure_category": category,
                            "error_message": err,
                        }
                    if redirects_remaining <= 0:
                        elapsed_ms = round((time.perf_counter() - overall_start) * 1000.0, 2)
                        return {
                            "status_code": response.status_code,
                            "response_time_ms": elapsed_ms,
                            "dns_time_ms": timing_bag.get("dns_time_ms"),
                            "connect_time_ms": timing_bag.get("connect_time_ms"),
                            "ttfb_ms": ttfb_ms,
                            "resolved_ip": timing_bag.get("resolved_ip"),
                            "is_success": False,
                            "failure_category": FailureCategory.REDIRECT_LIMIT,
                            "error_message": f"Exceeded maximum redirect hops ({cfg.max_redirects})",
                        }
                    redirects_remaining -= 1
                    current_url = resolve_redirect_url(current_url, response.headers["location"])
                    continue

                elapsed_ms = round((time.perf_counter() - overall_start) * 1000.0, 2)
                is_ok, category, err = self._classify_status(
                    response.status_code, endpoint.expected_status_code
                )
                return {
                    "status_code": response.status_code,
                    "response_time_ms": elapsed_ms,
                    "dns_time_ms": timing_bag.get("dns_time_ms"),
                    "connect_time_ms": timing_bag.get("connect_time_ms"),
                    "ttfb_ms": ttfb_ms if ttfb_ms is not None else elapsed_ms,
                    "resolved_ip": timing_bag.get("resolved_ip"),
                    "is_success": is_ok,
                    "failure_category": category,
                    "error_message": err,
                }
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - overall_start) * 1000.0, 2)
            category, err = self._classify_exception(exc)
            return {
                "status_code": None,
                "response_time_ms": elapsed_ms,
                "dns_time_ms": timing_bag.get("dns_time_ms"),
                "connect_time_ms": timing_bag.get("connect_time_ms"),
                "ttfb_ms": None,
                "resolved_ip": timing_bag.get("resolved_ip"),
                "is_success": False,
                "failure_category": category,
                "error_message": err,
            }
        finally:
            dns_timing_ctx.reset(token)

    async def check_endpoint(
        self,
        endpoint_id: str,
        db: AsyncSession | None = None,
        manual: bool = False,
    ) -> dict[str, Any]:
        """
        Executes a check for an endpoint with per-endpoint mutual exclusion,
        circuit breaker check, smart transient retries with jitter, DB persistence,
        incident lifecycle handling, and WebSocket event emission.
        """
        lock = self._get_endpoint_lock(endpoint_id)
        if not manual and lock.locked():
            return {"skipped": "overlap_prevented", "endpoint_id": endpoint_id}

        async with lock:
            close_session = False
            if db is None:
                db = database.AsyncSessionLocal()
                close_session = True

            self.active_checks += 1
            try:
                stmt = (
                    select(MonitorEndpoint)
                    .options(selectinload(MonitorEndpoint.config))
                    .where(MonitorEndpoint.id == endpoint_id)
                )
                endpoint = (await db.execute(stmt)).scalar_one_or_none()
                if not endpoint:
                    return {"error": "Endpoint not found"}

                cfg = endpoint.config or MonitoringConfig(endpoint_id=endpoint.id)
                now = utc_now()

                # Circuit breaker gate for scheduled checks
                if (
                    not manual
                    and endpoint.circuit_state == CircuitState.OPEN
                    and endpoint.circuit_next_retry_at is not None
                ):
                    retry_at = endpoint.circuit_next_retry_at
                    if retry_at.tzinfo is None:
                        retry_at = retry_at.replace(tzinfo=UTC)
                    if now < retry_at:
                        endpoint.next_check_at = now + timedelta(seconds=endpoint.check_interval_seconds)
                        await db.commit()
                        return {
                            "endpoint_id": endpoint.id,
                            "status": endpoint.current_status.value,
                            "circuit_state": CircuitState.OPEN.value,
                            "skipped": "circuit_open",
                        }
                    endpoint.circuit_state = CircuitState.HALF_OPEN

                # Retry loop with exponential backoff + full jitter (transient errors only)
                max_attempts = 1 + max(0, cfg.max_retries)
                attempt = 0
                outcome: dict[str, Any] = {}

                while attempt < max_attempts:
                    attempt += 1
                    outcome = await self._execute_single_attempt(endpoint, cfg)
                    if outcome["is_success"]:
                        break
                    if outcome["failure_category"] not in _TRANSIENT_FAILURE_CATEGORIES:
                        # Permanent / config / SSRF error -> do NOT retry
                        break
                    if attempt < max_attempts:
                        cap = min(cfg.retry_max_delay_ms, cfg.retry_base_delay_ms * (2 ** (attempt - 1)))
                        sleep_ms = random.uniform(cfg.retry_base_delay_ms * 0.5, max(cfg.retry_base_delay_ms, cap))
                        await asyncio.sleep(sleep_ms / 1000.0)

                now = utc_now()
                is_success = bool(outcome["is_success"])
                latency_ms = outcome.get("response_time_ms")
                previous_status = endpoint.current_status

                if is_success:
                    endpoint.consecutive_failures = 0
                    endpoint.consecutive_successes += 1
                    endpoint.circuit_state = CircuitState.CLOSED
                    endpoint.circuit_opened_at = None
                    endpoint.circuit_next_retry_at = None
                    if latency_ms is not None and latency_ms >= endpoint.degraded_threshold_ms:
                        new_status = EndpointStatus.DEGRADED
                    else:
                        new_status = EndpointStatus.UP
                else:
                    endpoint.consecutive_successes = 0
                    endpoint.consecutive_failures += 1
                    new_status = EndpointStatus.DOWN
                    self.total_failures += 1

                    # Open circuit breaker when threshold reached
                    if endpoint.consecutive_failures >= cfg.circuit_breaker_threshold:
                        endpoint.circuit_state = CircuitState.OPEN
                        endpoint.circuit_opened_at = now
                        endpoint.circuit_next_retry_at = now + timedelta(
                            seconds=cfg.circuit_breaker_cooldown_seconds
                        )

                # Persist HealthCheckLog
                log_entry = HealthCheckLog(
                    endpoint_id=endpoint.id,
                    timestamp=now,
                    status_code=outcome.get("status_code"),
                    response_time_ms=latency_ms,
                    dns_time_ms=outcome.get("dns_time_ms"),
                    connect_time_ms=outcome.get("connect_time_ms"),
                    ttfb_ms=outcome.get("ttfb_ms"),
                    is_success=is_success,
                    failure_category=outcome["failure_category"],
                    attempt_count=attempt,
                    resolved_ip=outcome.get("resolved_ip"),
                    error_message=outcome.get("error_message"),
                )
                db.add(log_entry)

                # Update endpoint state
                endpoint.current_status = new_status
                endpoint.last_latency_ms = latency_ms
                endpoint.last_dns_ms = outcome.get("dns_time_ms")
                endpoint.last_connect_ms = outcome.get("connect_time_ms")
                endpoint.last_ttfb_ms = outcome.get("ttfb_ms")
                endpoint.last_status_code = outcome.get("status_code")
                endpoint.last_error_message = outcome.get("error_message")
                endpoint.last_failure_category = outcome["failure_category"]
                endpoint.last_checked_at = now
                endpoint.next_check_at = now + timedelta(seconds=endpoint.check_interval_seconds)
                endpoint.updated_at = now

                # Recompute 24h uptime efficiently in SQL
                since_24h = now - timedelta(hours=24)
                await db.flush()
                total_24h = (
                    await db.execute(
                        select(func.count(HealthCheckLog.id)).where(
                            HealthCheckLog.endpoint_id == endpoint.id,
                            HealthCheckLog.timestamp >= since_24h,
                        )
                    )
                ).scalar() or 0
                succ_24h = (
                    await db.execute(
                        select(func.count(HealthCheckLog.id)).where(
                            HealthCheckLog.endpoint_id == endpoint.id,
                            HealthCheckLog.timestamp >= since_24h,
                            HealthCheckLog.is_success.is_(True),
                        )
                    )
                ).scalar() or 0
                endpoint.uptime_percentage_24h = (
                    round((succ_24h / total_24h) * 100.0, 2) if total_24h > 0 else 100.0
                )

                # Incident lifecycle & notifications
                await incident_service.process_check_outcome(
                    db=db,
                    endpoint=endpoint,
                    previous_status=previous_status,
                    new_status=new_status,
                    failure_category=outcome["failure_category"],
                    error_message=outcome.get("error_message"),
                    latency_ms=latency_ms,
                )

                await db.commit()
                await db.refresh(endpoint)

                # Worker telemetry
                self.total_checks_executed += 1
                self._recent_check_timestamps.append(time.monotonic())
                if latency_ms is not None:
                    self._recent_durations_ms.append(float(latency_ms))

                result_payload = {
                    "endpoint_id": endpoint.id,
                    "name": endpoint.name,
                    "status": new_status.value,
                    "previous_status": previous_status.value,
                    "status_code": outcome.get("status_code"),
                    "latency_ms": latency_ms,
                    "dns_time_ms": outcome.get("dns_time_ms"),
                    "connect_time_ms": outcome.get("connect_time_ms"),
                    "ttfb_ms": outcome.get("ttfb_ms"),
                    "is_success": is_success,
                    "failure_category": outcome["failure_category"].value,
                    "attempt_count": attempt,
                    "error_message": outcome.get("error_message"),
                    "uptime_24h": endpoint.uptime_percentage_24h,
                    "circuit_state": endpoint.circuit_state.value,
                    "checked_at": now.isoformat(),
                }

                await ws_manager.send_to_user(
                    endpoint.user_id, "check_result", result_payload
                )
                return result_payload
            except Exception as exc:
                logger.error(f"[Poller] Error checking endpoint {endpoint_id}: {redact_secrets(str(exc))}")
                await db.rollback()
                return {"error": redact_secrets(str(exc))}
            finally:
                self.active_checks = max(0, self.active_checks - 1)
                if close_session:
                    await db.close()

    async def _bounded_check(self, endpoint_id: str) -> None:
        async with self._semaphore:
            await self.check_endpoint(endpoint_id, manual=False)

    def _spawn_check_task(self, endpoint_id: str) -> None:
        task = asyncio.create_task(self._bounded_check(endpoint_id))
        self._inflight_tasks.add(task)
        task.add_done_callback(self._inflight_tasks.discard)

    async def poll_due_endpoints(self) -> int:
        """Dispatches due active endpoints concurrently using bounded semaphore."""
        now = utc_now()
        async with database.AsyncSessionLocal() as db:
            stmt = select(MonitorEndpoint).where(
                MonitorEndpoint.is_active.is_(True),
                (MonitorEndpoint.next_check_at.is_(None)) | (MonitorEndpoint.next_check_at <= now),
            )
            due_endpoints = list((await db.execute(stmt)).scalars().all())
            if not due_endpoints:
                return 0

            due_ids = []
            for ep in due_endpoints:
                # Advance next_check_at optimistically before spawning so slow endpoints don't double-queue
                ep.next_check_at = now + timedelta(seconds=ep.check_interval_seconds)
                due_ids.append(ep.id)
            await db.commit()

        for eid in due_ids:
            self._spawn_check_task(eid)
        return len(due_ids)

    async def poll_all_active_endpoints(self) -> int:
        """Polls all active endpoints immediately (useful for manual batch / benchmarks)."""
        async with database.AsyncSessionLocal() as db:
            stmt = select(MonitorEndpoint.id).where(MonitorEndpoint.is_active.is_(True))
            endpoint_ids = list((await db.execute(stmt)).scalars().all())

        if not endpoint_ids:
            return 0

        await asyncio.gather(
            *(self._bounded_check(eid) for eid in endpoint_ids),
            return_exceptions=True,
        )
        return len(endpoint_ids)

    async def prune_old_logs(self) -> int:
        """Deletes HealthCheckLog rows older than DATA_RETENTION_DAYS."""
        cutoff = utc_now() - timedelta(days=settings.DATA_RETENTION_DAYS)
        async with database.AsyncSessionLocal() as db:
            stmt = delete(HealthCheckLog).where(HealthCheckLog.timestamp < cutoff)
            res = await db.execute(stmt)
            await db.commit()
            return int(getattr(res, "rowcount", 0) or 0)

    def get_worker_health(self) -> dict[str, Any]:
        now_mono = time.monotonic()
        cutoff = now_mono - 60.0
        while self._recent_check_timestamps and self._recent_check_timestamps[0] < cutoff:
            self._recent_check_timestamps.popleft()

        checks_per_min = float(len(self._recent_check_timestamps))
        avg_dur = (
            round(sum(self._recent_durations_ms) / len(self._recent_durations_ms), 2)
            if self._recent_durations_ms
            else 0.0
        )

        try:
            mem_mb = round(self._process.memory_info().rss / (1024 * 1024), 2)
            cpu_pct = round(self._process.cpu_percent(interval=None), 1)
        except Exception:
            mem_mb = 0.0
            cpu_pct = 0.0

        return {
            "is_running": self.is_running,
            "started_at": self.started_at,
            "last_heartbeat_at": self.last_heartbeat_at,
            "active_checks": self.active_checks,
            "concurrency_limit": settings.POLLER_CONCURRENCY_LIMIT,
            "total_checks_executed": self.total_checks_executed,
            "total_failures": self.total_failures,
            "checks_per_minute": checks_per_min,
            "avg_check_duration_ms": avg_dur,
            "active_websocket_connections": ws_manager.total_connections,
            "cpu_percent": cpu_pct,
            "memory_mb": mem_mb,
            "extra": {
                "inflight_tasks": len(self._inflight_tasks),
                "retention_days": settings.DATA_RETENTION_DAYS,
            },
        }

    async def _run_loop(self) -> None:
        logger.info("[Poller] Scheduler loop started.")
        self.started_at = utc_now()
        self._process.cpu_percent(interval=None)
        tick_count = 0

        while self.is_running:
            self.last_heartbeat_at = utc_now()
            try:
                await self.poll_due_endpoints()
            except Exception as exc:
                logger.error(f"[Poller] Scheduler tick error: {redact_secrets(str(exc))}")

            tick_count += 1
            if tick_count % 10 == 0 and ws_manager.total_connections > 0:
                health = self.get_worker_health()
                health_json = {
                    **health,
                    "started_at": health["started_at"].isoformat() if health["started_at"] else None,
                    "last_heartbeat_at": health["last_heartbeat_at"].isoformat() if health["last_heartbeat_at"] else None,
                }
                await ws_manager.broadcast_worker_health(health_json)

            await asyncio.sleep(settings.POLLER_SCHEDULER_TICK_SECONDS)

    async def _maintenance_loop(self) -> None:
        while self.is_running:
            try:
                await asyncio.sleep(3600)
                if self.is_running:
                    deleted = await self.prune_old_logs()
                    if deleted:
                        logger.info(f"[Poller] Pruned {deleted} expired health check logs.")
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.error(f"[Poller] Maintenance error: {redact_secrets(str(exc))}")

    def start(self) -> None:
        if settings.ENABLE_BACKGROUND_POLLER and not self.is_running:
            self.is_running = True
            self._scheduler_task = asyncio.create_task(self._run_loop())
            self._maintenance_task = asyncio.create_task(self._maintenance_loop())

    async def stop(self) -> None:
        self.is_running = False
        for task in (self._scheduler_task, self._maintenance_task):
            if task and not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

        if self._inflight_tasks:
            logger.info(f"[Poller] Draining {len(self._inflight_tasks)} in-flight checks...")
            try:
                await asyncio.wait_for(
                    asyncio.gather(*list(self._inflight_tasks), return_exceptions=True),
                    timeout=settings.GRACEFUL_SHUTDOWN_TIMEOUT_SECONDS,
                )
            except TimeoutError:
                logger.warning("[Poller] Graceful drain timeout exceeded; cancelling remaining tasks.")
                for t in list(self._inflight_tasks):
                    t.cancel()

        await self.close_clients()
        logger.info("[Poller] Shutdown complete.")


poller = PollingEngine()
