from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.database import get_db
from app.models.schemas import DashboardSummary
from app.services.metrics_service import metrics_service

router = APIRouter(prefix="/analytics", tags=["Global Analytics & Metrics"])

@router.get("/summary", response_model=DashboardSummary)
async def get_dashboard_summary(db: AsyncSession = Depends(get_db)):
    """Fetches global summary metrics (Total endpoints, Uptime %, Latency avg, Outages)."""
    return await metrics_service.get_dashboard_summary(db)
