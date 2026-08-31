import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.pool import StaticPool
from app.db import database
from app.main import app
from app.models.models import User, MonitorEndpoint, EndpointStatus
from app.core.security import get_password_hash, create_access_token

test_engine = create_async_engine(
    "sqlite+aiosqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
    echo=False
)

TestAsyncSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)

database.AsyncSessionLocal = TestAsyncSessionLocal

async def override_get_db():
    async with TestAsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

app.dependency_overrides[database.get_db] = override_get_db

@pytest.fixture(autouse=True)
async def setup_db():
    async with test_engine.begin() as conn:
        await conn.run_sync(database.Base.metadata.create_all)
    yield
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
            is_active=True
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user

@pytest.fixture
def user_token(test_user):
    return create_access_token(subject=test_user.id)

@pytest.fixture
async def test_endpoint(test_user):
    async with TestAsyncSessionLocal() as db:
        endpoint = MonitorEndpoint(
            user_id=test_user.id,
            name="Test Service API",
            url="https://api.github.com",
            http_method="GET",
            expected_status_code=200,
            check_interval_seconds=60,
            timeout_seconds=5.0,
            is_active=True,
            current_status=EndpointStatus.PENDING,
            uptime_percentage_24h=100.0
        )
        db.add(endpoint)
        await db.commit()
        await db.refresh(endpoint)
        return endpoint
