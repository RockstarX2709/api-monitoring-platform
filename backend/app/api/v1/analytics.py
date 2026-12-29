from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.database import get_db
from app.models.models import User
from app.models.schemas import (
    AnalyticsOverviewResponse,
    DashboardSummary,
    WorkerHealthResponse,
)
from app.services.analytics_service import analytics_service
from app.services.poller import poller

router = APIRouter(prefix="/analytics", tags=["Global Analytics & Worker Health"])


@router.get("/summary", response_model=DashboardSummary)
async def get_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await analytics_service.get_dashboard_summary(db, current_user.id)


@router.get("/overview", response_model=AnalyticsOverviewResponse)
async def get_analytics_overview(
    hours: int = Query(default=24, ge=1, le=168),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await analytics_service.get_analytics_overview(db, current_user.id, hours=hours)


@router.get("/worker-health", response_model=WorkerHealthResponse)
async def get_worker_health(
    current_user: User = Depends(get_current_user),
):
    return WorkerHealthResponse(**poller.get_worker_health())
