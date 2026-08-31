from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.future import select
from sqlalchemy import func
from app.core.config import settings
from app.db import database
from app.models.models import MonitorEndpoint, EndpointStatus
from app.services.poller import poller
from app.api.v1 import auth, endpoints, alerts, analytics

async def seed_initial_monitors():
    """Seeds default sample endpoints for instant observability out-of-the-box."""
    async with database.AsyncSessionLocal() as db:
        stmt = select(func.count(MonitorEndpoint.id))
        res = await db.execute(stmt)
        count = res.scalar() or 0

        if count == 0:
            sample_endpoints = [
                MonitorEndpoint(
                    name="GitHub Public API",
                    url="https://api.github.com",
                    http_method="GET",
                    expected_status_code=200,
                    check_interval_seconds=60,
                    timeout_seconds=10.0,
                    is_active=True,
                    current_status=EndpointStatus.PENDING,
                    uptime_percentage_24h=100.0
                ),
                MonitorEndpoint(
                    name="HTTPBin Healthcheck",
                    url="https://httpbin.org/status/200",
                    http_method="GET",
                    expected_status_code=200,
                    check_interval_seconds=60,
                    timeout_seconds=10.0,
                    is_active=True,
                    current_status=EndpointStatus.PENDING,
                    uptime_percentage_24h=100.0
                ),
                MonitorEndpoint(
                    name="Cloudflare DNS Resolver",
                    url="https://1.1.1.1",
                    http_method="GET",
                    expected_status_code=200,
                    check_interval_seconds=60,
                    timeout_seconds=10.0,
                    is_active=True,
                    current_status=EndpointStatus.PENDING,
                    uptime_percentage_24h=100.0
                ),
                MonitorEndpoint(
                    name="JSONPlaceholder Mock Backend",
                    url="https://jsonplaceholder.typicode.com/posts/1",
                    http_method="GET",
                    expected_status_code=200,
                    check_interval_seconds=60,
                    timeout_seconds=10.0,
                    is_active=True,
                    current_status=EndpointStatus.PENDING,
                    uptime_percentage_24h=100.0
                ),
            ]
            db.add_all(sample_endpoints)
            await db.commit()
            print(f"[Main] Seeded {len(sample_endpoints)} sample monitoring endpoints.")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    print("[Main] Initializing database tables...")
    await database.init_db()
    await seed_initial_monitors()
    print("[Main] Starting concurrent background polling engine...")
    poller.start()
    yield
    # Shutdown
    print("[Main] Stopping background polling engine...")
    poller.stop()

app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Real-time API availability, network latency, and service health monitoring platform.",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API Routers
app.include_router(auth.router, prefix=settings.API_V1_STR)
app.include_router(endpoints.router, prefix=settings.API_V1_STR)
app.include_router(alerts.router, prefix=settings.API_V1_STR)
app.include_router(analytics.router, prefix=settings.API_V1_STR)

@app.get("/health", tags=["System Health"])
async def health_check():
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "poller_active": poller.is_running
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
