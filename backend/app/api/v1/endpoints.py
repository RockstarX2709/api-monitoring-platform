from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.db.database import get_db
from app.models.models import User, MonitorEndpoint, EndpointStatus
from app.models.schemas import (
    EndpointCreate, EndpointUpdate, EndpointResponse, EndpointDetailResponse
)
from app.services.poller import poller
from app.services.metrics_service import metrics_service
from app.api.deps import get_current_user, get_optional_user

router = APIRouter(prefix="/endpoints", tags=["Endpoint Management"])

@router.post("", response_model=EndpointResponse, status_code=status.HTTP_201_CREATED)
async def create_endpoint(
    payload: EndpointCreate,
    background_tasks: BackgroundTasks,
    user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db)
):
    """Registers a new HTTP target URL for automated availability and latency polling."""
    endpoint = MonitorEndpoint(
        user_id=user.id if user else None,
        name=payload.name,
        url=payload.url,
        http_method=payload.http_method or "GET",
        expected_status_code=payload.expected_status_code or 200,
        check_interval_seconds=payload.check_interval_seconds or 60,
        timeout_seconds=payload.timeout_seconds or 10.0,
        is_active=True,
        current_status=EndpointStatus.PENDING,
        uptime_percentage_24h=100.0
    )
    db.add(endpoint)
    await db.commit()
    await db.refresh(endpoint)

    # Immediately schedule an initial check in background
    background_tasks.add_task(poller.check_endpoint, endpoint.id)

    return EndpointResponse.from_orm(endpoint)

@router.get("", response_model=List[EndpointResponse])
async def list_endpoints(
    user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db)
):
    """Returns all registered endpoints with their real-time status and 24h uptime."""
    stmt = select(MonitorEndpoint).order_by(MonitorEndpoint.created_at.desc())
    res = await db.execute(stmt)
    endpoints = res.scalars().all()
    return [EndpointResponse.from_orm(e) for e in endpoints]

@router.get("/{endpoint_id}", response_model=EndpointDetailResponse)
async def get_endpoint_detail(
    endpoint_id: str,
    hours: int = Query(24, ge=1, le=168),
    db: AsyncSession = Depends(get_db)
):
    """Fetches detailed endpoint metrics, historical latency timeseries, and check logs."""
    stmt = select(MonitorEndpoint).where(MonitorEndpoint.id == endpoint_id)
    res = await db.execute(stmt)
    endpoint = res.scalar_one_or_none()

    if not endpoint:
        raise HTTPException(status_code=404, detail="Endpoint not found")

    return await metrics_service.get_endpoint_detail(db, endpoint, hours=hours)

@router.put("/{endpoint_id}", response_model=EndpointResponse)
async def update_endpoint(
    endpoint_id: str,
    payload: EndpointUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Updates target endpoint configuration (URL, expected code, check interval, active status)."""
    stmt = select(MonitorEndpoint).where(MonitorEndpoint.id == endpoint_id)
    res = await db.execute(stmt)
    endpoint = res.scalar_one_or_none()

    if not endpoint:
        raise HTTPException(status_code=404, detail="Endpoint not found")

    if payload.name is not None:
        endpoint.name = payload.name
    if payload.url is not None:
        endpoint.url = payload.url
    if payload.http_method is not None:
        endpoint.http_method = payload.http_method
    if payload.expected_status_code is not None:
        endpoint.expected_status_code = payload.expected_status_code
    if payload.check_interval_seconds is not None:
        endpoint.check_interval_seconds = payload.check_interval_seconds
    if payload.timeout_seconds is not None:
        endpoint.timeout_seconds = payload.timeout_seconds
    if payload.is_active is not None:
        endpoint.is_active = payload.is_active

    await db.commit()
    await db.refresh(endpoint)
    return EndpointResponse.from_orm(endpoint)

@router.delete("/{endpoint_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_endpoint(
    endpoint_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Deletes endpoint and all historical timeseries logs."""
    stmt = select(MonitorEndpoint).where(MonitorEndpoint.id == endpoint_id)
    res = await db.execute(stmt)
    endpoint = res.scalar_one_or_none()

    if not endpoint:
        raise HTTPException(status_code=404, detail="Endpoint not found")

    await db.delete(endpoint)
    await db.commit()
    return None

@router.post("/{endpoint_id}/check", response_model=EndpointResponse)
async def trigger_manual_check(
    endpoint_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Manually triggers an instant HTTP ping and returns updated health stats."""
    stmt = select(MonitorEndpoint).where(MonitorEndpoint.id == endpoint_id)
    res = await db.execute(stmt)
    endpoint = res.scalar_one_or_none()

    if not endpoint:
        raise HTTPException(status_code=404, detail="Endpoint not found")

    await poller.check_endpoint(endpoint_id, db=db)
    await db.refresh(endpoint)
    return EndpointResponse.from_orm(endpoint)
