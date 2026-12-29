import asyncio
from dataclasses import dataclass, field
from typing import Dict
from httpx import ASGITransport, AsyncClient
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.middleware import rate_limiter
from app.core.security import create_access_token, get_password_hash
from app.db import database
from app.main import app
from app.models.models import (
    CircuitState,
    EndpointStatus,
    MonitorEndpoint,
    MonitoringConfig,
    User,
    UserPreference,
)
from app.services.poller import poller

test_engine = create_async_engine(
    "sqlite+aiosqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
    echo=False,
)

TestAsyncSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

database.AsyncSessionLocal = TestAsyncSessionLocal


async def override_get_db():
    async with TestAsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


app.dependency_overrides[database.get_db] = override_get_db


@dataclass
class LocalTargetState:
    port: int
    base_url: str
    mode: str = "healthy"
    flaky_failures_remaining: int = 2
    delay_seconds: float = 0.0
    requests_received: Dict[str, int] = field(default_factory=dict)


@pytest.fixture
async def local_target_server():
    """Real local HTTP/1.1 test server for deterministic integration tests."""
    state = LocalTargetState(port=0, base_url="")

    async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        try:
            raw = await asyncio.wait_for(reader.read(4096), timeout=5.0)
            if not raw:
                writer.close()
                return
            first_line = raw.decode("utf-8", errors="ignore").splitlines()[0]
            parts = first_line.split(" ")
            path = parts[1] if len(parts) > 1 else "/"
            state.requests_received[path] = state.requests_received.get(path, 0) + 1

            if state.delay_seconds > 0:
                await asyncio.sleep(state.delay_seconds)

            status_line = "200 OK"
            headers = "Content-Type: application/json\r\n"
            body = '{"ok": true}'

            if path == "/slow":
                await asyncio.sleep(0.25)
                body = '{"slow": true}'
            elif path == "/fail":
                status_line = "503 Service Unavailable"
                body = '{"error": "unavailable"}'
            elif path == "/bad-client":
                status_line = "404 Not Found"
                body = '{"error": "not found"}'
            elif path == "/flaky":
                if state.flaky_failures_remaining > 0:
                    state.flaky_failures_remaining -= 1
                    status_line = "503 Service Unavailable"
                    body = '{"error": "transient"}'
                else:
                    body = '{"recovered": true}'
            elif path == "/toggle":
                if state.mode == "down":
                    status_line = "503 Service Unavailable"
                    body = '{"status": "down"}'
                else:
                    body = '{"status": "up"}'
            elif path == "/redirect-safe":
                status_line = "302 Found"
                headers += "Location: /ok\r\n"
                body = ""
            elif path == "/redirect-ssrf":
                status_line = "302 Found"
                headers += "Location: http://169.254.169.254/latest/meta-data/\r\n"
                body = ""
            elif path == "/redirect-loop":
                status_line = "302 Found"
                headers += "Location: /redirect-loop\r\n"
                body = ""

            resp = (
                f"HTTP/1.1 {status_line}\r\n"
                f"{headers}"
                f"Content-Length: {len(body)}\r\n"
                f"Connection: close\r\n\r\n"
                f"{body}"
            )
            writer.write(resp.encode("utf-8"))
            await writer.drain()
        except Exception:
            pass
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception:
                pass

    server = await asyncio.start_server(handle_client, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    state.port = port
    state.base_url = f"http://127.0.0.1:{port}"
    try:
        yield state
    finally:
        server.close()
        await server.wait_closed()


@pytest.fixture(autouse=True)
async def setup_db():
    rate_limiter._hits.clear()
    async with test_engine.begin() as conn:
        await conn.run_sync(database.Base.metadata.create_all)
    yield
    await poller.close_clients()
    poller._endpoint_locks.clear()
    async with test_engine.begin() as conn:
        await conn.run_sync(database.Base.metadata.drop_all)


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
async def test_user():
    async with TestAsyncSessionLocal() as db:
        user = User(
            email="sre@testcorp.com",
            hashed_password=get_password_hash("srepassword123"),
            full_name="Reliability Engineer",
            is_active=True,
        )
        db.add(user)
        await db.flush()
        db.add(UserPreference(user_id=user.id, alert_email="sre@testcorp.com"))
        await db.commit()
        await db.refresh(user)
        return user


@pytest.fixture
async def second_user():
    async with TestAsyncSessionLocal() as db:
        user = User(
            email="other@testcorp.com",
            hashed_password=get_password_hash("otherpass123"),
            full_name="Other Tenant",
            is_active=True,
        )
        db.add(user)
        await db.flush()
        db.add(UserPreference(user_id=user.id, alert_email="other@testcorp.com"))
        await db.commit()
        await db.refresh(user)
        return user


@pytest.fixture
def user_token(test_user):
    return create_access_token(subject=test_user.id)


@pytest.fixture
def second_user_token(second_user):
    return create_access_token(subject=second_user.id)


@pytest.fixture
async def test_endpoint(test_user, local_target_server):
    async with TestAsyncSessionLocal() as db:
        endpoint = MonitorEndpoint(
            user_id=test_user.id,
            name="Local Service API",
            url=f"{local_target_server.base_url}/ok",
            http_method="GET",
            expected_status_code=200,
            check_interval_seconds=60,
            timeout_seconds=5.0,
            degraded_threshold_ms=1000.0,
            is_active=True,
            current_status=EndpointStatus.PENDING,
            circuit_state=CircuitState.CLOSED,
            uptime_percentage_24h=100.0,
        )
        db.add(endpoint)
        await db.flush()
        db.add(MonitoringConfig(endpoint_id=endpoint.id))
        await db.commit()
        await db.refresh(endpoint)
        return endpoint
