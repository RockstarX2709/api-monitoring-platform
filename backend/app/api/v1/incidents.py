import math

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.security import utc_now
from app.db.database import get_db
from app.models.models import IncidentStatus, User
from app.models.schemas import (
    IncidentAcknowledgeRequest,
    IncidentResolveRequest,
    IncidentResponse,
    PaginatedResponse,
)
from app.repositories.endpoint_repo import EndpointRepository
from app.repositories.incident_repo import IncidentRepository
from app.services.incident_service import IncidentService
from app.services.websocket_manager import ws_manager

router = APIRouter(prefix="/incidents", tags=["Incident Management"])


@router.get("", response_model=PaginatedResponse[IncidentResponse])
async def list_incidents(
    status_filter: IncidentStatus | None = Query(default=None, alias="status"),
    endpoint_id: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    rows, total = await IncidentRepository.list_for_user(
        db=db,
        user_id=current_user.id,
        status_filter=status_filter,
        endpoint_id=endpoint_id,
        page=page,
        page_size=page_size,
    )
    items = []
    for inc, ep_name, ep_url in rows:
        resp = IncidentResponse.model_validate(inc)
        resp.endpoint_name = ep_name
        resp.endpoint_url = ep_url
        items.append(resp)

    total_pages = max(1, math.ceil(total / page_size))
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post("/{incident_id}/acknowledge", response_model=IncidentResponse)
async def acknowledge_incident(
    incident_id: str,
    payload: IncidentAcknowledgeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    incident = await IncidentRepository.get_by_id_for_user(db, incident_id, current_user.id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    if incident.status == IncidentStatus.RESOLVED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cannot acknowledge an already resolved incident.",
        )

    now = utc_now()
    incident.status = IncidentStatus.ACKNOWLEDGED
    incident.acknowledged_at = incident.acknowledged_at or now
    if payload.note:
        incident.acknowledgement_note = payload.note.strip()
    await db.commit()
    await db.refresh(incident)

    ep = await EndpointRepository.get_by_id_for_user(db, incident.endpoint_id, current_user.id)
    resp = IncidentResponse.model_validate(incident)
    if ep:
        resp.endpoint_name = ep.name
        resp.endpoint_url = ep.url

    await ws_manager.send_to_user(
        current_user.id,
        "incident_updated",
        {
            "id": incident.id,
            "endpoint_id": incident.endpoint_id,
            "status": incident.status.value,
            "acknowledged_at": incident.acknowledged_at.isoformat() if incident.acknowledged_at else None,
        },
    )
    return resp


@router.post("/{incident_id}/resolve", response_model=IncidentResponse)
async def resolve_incident(
    incident_id: str,
    payload: IncidentResolveRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    incident = await IncidentRepository.get_by_id_for_user(db, incident_id, current_user.id)
    if not incident:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found")
    if incident.status == IncidentStatus.RESOLVED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Incident is already resolved.",
        )

    now = utc_now()
    started = IncidentService._ensure_utc(incident.started_at) or now
    incident.status = IncidentStatus.RESOLVED
    incident.resolved_at = now
    incident.duration_seconds = round(max(0.0, (now - started).total_seconds()), 2)
    if payload.note:
        incident.acknowledgement_note = payload.note.strip()
    await db.commit()
    await db.refresh(incident)

    ep = await EndpointRepository.get_by_id_for_user(db, incident.endpoint_id, current_user.id)
    resp = IncidentResponse.model_validate(incident)
    if ep:
        resp.endpoint_name = ep.name
        resp.endpoint_url = ep.url

    await ws_manager.send_to_user(
        current_user.id,
        "incident_updated",
        {
            "id": incident.id,
            "endpoint_id": incident.endpoint_id,
            "status": incident.status.value,
            "resolved_at": now.isoformat(),
            "duration_seconds": incident.duration_seconds,
        },
    )
    return resp
