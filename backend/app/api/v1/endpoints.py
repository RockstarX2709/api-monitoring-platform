import math
import socket
from urllib.parse import urlparse

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.middleware import enforce_manual_check_rate_limit
from app.db.database import get_db
from app.models.models import EndpointStatus, User
from app.models.schemas import (
    EndpointCreate,
    EndpointDetailResponse,
    EndpointResponse,
    EndpointUpdate,
    HealthCheckLogItem,
    PaginatedResponse,
)
from app.repositories.analytics_repo import AnalyticsRepository
from app.repositories.endpoint_repo import EndpointRepository
from app.services.analytics_service import analytics_service
from app.services.poller import poller
from app.services.ssrf_service import SsrfError, resolve_and_validate_host

router = APIRouter(prefix="/endpoints", tags=["Endpoint Management"])


async def _enforce_ssrf_dns_if_resolvable(url: str) -> None:
    """Rejects URLs whose DNS resolves to blocked private/loopback/metadata IPs."""
    if settings.ALLOW_PRIVATE_MONITORING_URLS:
        return
    parsed = urlparse(url)
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
    try:
        await resolve_and_validate_host(host, port, allow_private=False)
    except SsrfError as exc:
        # Allow NXDOMAIN at registration time (so users can monitor domains before DNS propagation
        # or test DNS failure alerting), while strictly blocking any resolved private/internal IP.
        if "DNS resolution failed" in str(exc) or isinstance(exc.__cause__, socket.gaierror):
            return
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Target URL rejected by SSRF policy: {exc}",
        ) from exc


@router.post("", response_model=EndpointResponse, status_code=status.HTTP_201_CREATED)
async def create_endpoint(
    payload: EndpointCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _enforce_ssrf_dns_if_resolvable(payload.url)

    try:
        endpoint = await EndpointRepository.create(db, current_user.id, payload)
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An endpoint with this name already exists in your workspace.",
        ) from exc

    background_tasks.add_task(poller.check_endpoint, endpoint.id)
    return analytics_service.to_endpoint_response(endpoint)


@router.get("", response_model=PaginatedResponse[EndpointResponse])
async def list_endpoints(
    search: str | None = Query(default=None, max_length=120),
    status_filter: EndpointStatus | None = Query(default=None, alias="status"),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    items, total = await EndpointRepository.list_for_user(
        db=db,
        user_id=current_user.id,
        search=search,
        status_filter=status_filter,
        is_active=is_active,
        page=page,
        page_size=page_size,
    )
    total_pages = max(1, math.ceil(total / page_size))
    return PaginatedResponse(
        items=[analytics_service.to_endpoint_response(e) for e in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get("/{endpoint_id}", response_model=EndpointDetailResponse)
async def get_endpoint_detail(
    endpoint_id: str,
    hours: int = Query(default=24, ge=1, le=168),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    endpoint = await EndpointRepository.get_by_id_for_user(db, endpoint_id, current_user.id)
    if not endpoint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Endpoint not found")
    return await analytics_service.get_endpoint_detail(db, endpoint, hours=hours)


@router.get("/{endpoint_id}/logs", response_model=PaginatedResponse[HealthCheckLogItem])
async def get_endpoint_logs(
    endpoint_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    endpoint = await EndpointRepository.get_by_id_for_user(db, endpoint_id, current_user.id)
    if not endpoint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Endpoint not found")

    items, total = await AnalyticsRepository.get_endpoint_logs_paginated(
        db, endpoint.id, page=page, page_size=page_size
    )
    total_pages = max(1, math.ceil(total / page_size))
    return PaginatedResponse(
        items=[HealthCheckLogItem.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.put("/{endpoint_id}", response_model=EndpointResponse)
async def update_endpoint(
    endpoint_id: str,
    payload: EndpointUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    endpoint = await EndpointRepository.get_by_id_for_user(db, endpoint_id, current_user.id)
    if not endpoint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Endpoint not found")

    if payload.url is not None:
        await _enforce_ssrf_dns_if_resolvable(payload.url)

    try:
        updated = await EndpointRepository.update(db, endpoint, payload)
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An endpoint with this name already exists in your workspace.",
        ) from exc

    return analytics_service.to_endpoint_response(updated)


@router.delete("/{endpoint_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_endpoint(
    endpoint_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    endpoint = await EndpointRepository.get_by_id_for_user(db, endpoint_id, current_user.id)
    if not endpoint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Endpoint not found")
    await EndpointRepository.delete(db, endpoint)
    return None


@router.post(
    "/{endpoint_id}/check",
    response_model=EndpointResponse,
    dependencies=[Depends(enforce_manual_check_rate_limit)],
)
async def trigger_manual_check(
    endpoint_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    endpoint = await EndpointRepository.get_by_id_for_user(db, endpoint_id, current_user.id)
    if not endpoint:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Endpoint not found")

    await poller.check_endpoint(endpoint.id, db=db, manual=True)
    refreshed = await EndpointRepository.get_by_id_for_user(db, endpoint.id, current_user.id)
    return analytics_service.to_endpoint_response(refreshed)  # type: ignore[arg-type]
