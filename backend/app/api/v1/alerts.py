from typing import List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import desc
from app.db.database import get_db
from app.models.models import IncidentAlert, MonitorEndpoint
from app.models.schemas import IncidentAlertResponse

router = APIRouter(prefix="/alerts", tags=["Incident Alerts & Outages"])

@router.get("", response_model=List[IncidentAlertResponse])
async def list_incident_alerts(
    resolved: bool = Query(None, description="Filter by resolved status"),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db)
):
    """Lists recent service outage and latency degradation incident alerts."""
    stmt = (
        select(IncidentAlert, MonitorEndpoint.name, MonitorEndpoint.url)
        .join(MonitorEndpoint, IncidentAlert.endpoint_id == MonitorEndpoint.id)
        .order_by(desc(IncidentAlert.started_at))
        .limit(limit)
    )
    if resolved is not None:
        stmt = stmt.where(IncidentAlert.resolved == resolved)

    res = await db.execute(stmt)
    rows = res.all()

    alert_responses = []
    for alert, endpoint_name, endpoint_url in rows:
        resp = IncidentAlertResponse.from_orm(alert)
        resp.endpoint_name = endpoint_name
        resp.endpoint_url = endpoint_url
        alert_responses.append(resp)

    return alert_responses
