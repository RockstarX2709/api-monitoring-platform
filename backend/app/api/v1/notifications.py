import math

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.security import utc_now
from app.db.database import get_db
from app.models.models import User
from app.models.schemas import (
    NotificationLogResponse,
    PaginatedResponse,
    TestNotificationRequest,
    UserPreferenceSchema,
)
from app.repositories.notification_repo import NotificationRepository
from app.services.notification_service import notification_service
from app.services.ssrf_service import SsrfError, validate_url_and_dns

router = APIRouter(prefix="/notifications", tags=["Notifications & Preferences"])


@router.get("/preferences", response_model=UserPreferenceSchema)
async def get_preferences(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    pref = await NotificationRepository.get_or_create_preferences(
        db, current_user.id, default_email=current_user.email
    )
    return UserPreferenceSchema.model_validate(pref)


@router.put("/preferences", response_model=UserPreferenceSchema)
async def update_preferences(
    payload: UserPreferenceSchema,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if payload.webhook_url:
        try:
            await validate_url_and_dns(payload.webhook_url)
        except SsrfError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Webhook URL rejected by SSRF policy: {exc}",
            ) from exc

    pref = await NotificationRepository.get_or_create_preferences(
        db, current_user.id, default_email=current_user.email
    )
    for field, val in payload.model_dump().items():
        setattr(pref, field, val)
    pref.updated_at = utc_now()
    await db.commit()
    await db.refresh(pref)
    return UserPreferenceSchema.model_validate(pref)


@router.get("/logs", response_model=PaginatedResponse[NotificationLogResponse])
async def list_notification_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    items, total = await NotificationRepository.list_logs_for_user(
        db, current_user.id, page=page, page_size=page_size
    )
    total_pages = max(1, math.ceil(total / page_size))
    return PaginatedResponse(
        items=[NotificationLogResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.post("/test", response_model=NotificationLogResponse)
async def send_test_notification(
    payload: TestNotificationRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    log = await notification_service.send_test_notification(db, current_user, payload.channel)
    return NotificationLogResponse.model_validate(log)
