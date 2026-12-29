import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1 import analytics, auth, endpoints, incidents, notifications, ws
from app.core.config import settings
from app.core.logging import configure_logging
from app.core.middleware import RequestContextAndSecurityMiddleware
from app.db import database
from app.services.poller import poller

configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing database schema...")
    await database.init_db()
    logger.info("Starting asynchronous polling engine...")
    poller.start()
    try:
        yield
    finally:
        logger.info("Shutting down asynchronous polling engine...")
        await poller.stop()
        await database.dispose_db()


app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Production-grade API availability, latency, and incident observability platform.",
    version=settings.VERSION,
    lifespan=lifespan,
)

app.add_middleware(RequestContextAndSecurityMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)

app.include_router(auth.router, prefix=settings.API_V1_STR)
app.include_router(endpoints.router, prefix=settings.API_V1_STR)
app.include_router(incidents.router, prefix=settings.API_V1_STR)
app.include_router(notifications.router, prefix=settings.API_V1_STR)
app.include_router(analytics.router, prefix=settings.API_V1_STR)
app.include_router(ws.router, prefix=settings.API_V1_STR)


@app.get("/health", tags=["System Health"])
async def health_check():
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "poller_active": poller.is_running,
    }


@app.get("/health/ready", tags=["System Health"])
async def readiness_check(db: AsyncSession = Depends(database.get_db)):
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database readiness check failed",
        ) from exc

    return {
        "status": "ready",
        "database": "connected",
        "poller_active": poller.is_running,
        "active_checks": poller.active_checks,
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
