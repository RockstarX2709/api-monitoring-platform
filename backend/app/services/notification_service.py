import logging
from datetime import timedelta
from email.message import EmailMessage

import aiosmtplib
import httpx
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import redact_secrets
from app.core.security import utc_now
from app.models.models import (
    AlertType,
    Incident,
    MonitorEndpoint,
    NotificationChannel,
    NotificationLog,
    NotificationStatus,
    User,
)
from app.repositories.notification_repo import NotificationRepository
from app.services.ssrf_service import SsrfError, SsrfSafeNetworkBackend, validate_url_and_dns

logger = logging.getLogger(__name__)


class NotificationService:
    """Dispatches incident and recovery notifications via Email, Webhook, and In-App logs."""

    async def _is_in_cooldown(
        self,
        db: AsyncSession,
        user_id: str,
        endpoint_id: str | None,
        event_type: AlertType,
        cooldown_seconds: int,
    ) -> bool:
        if event_type == AlertType.RECOVERED:
            return False

        since = utc_now() - timedelta(seconds=cooldown_seconds)
        stmt = (
            select(NotificationLog)
            .where(
                NotificationLog.user_id == user_id,
                NotificationLog.endpoint_id == endpoint_id,
                NotificationLog.event_type == event_type,
                NotificationLog.status == NotificationStatus.SENT,
                NotificationLog.created_at >= since,
            )
            .order_by(desc(NotificationLog.created_at))
            .limit(1)
        )
        return (await db.execute(stmt)).scalar_one_or_none() is not None

    async def _send_email(self, recipient: str, subject: str, body: str) -> tuple[bool, str | None]:
        if not settings.SMTP_HOST:
            return False, "SMTP_HOST not configured"

        msg = EmailMessage()
        msg["From"] = settings.SMTP_FROM_EMAIL
        msg["To"] = recipient
        msg["Subject"] = subject
        msg.set_content(body)

        try:
            await aiosmtplib.send(
                msg,
                hostname=settings.SMTP_HOST,
                port=settings.SMTP_PORT,
                username=settings.SMTP_USERNAME or None,
                password=settings.SMTP_PASSWORD or None,
                start_tls=settings.SMTP_USE_TLS,
                timeout=10.0,
            )
            return True, None
        except Exception as exc:
            return False, redact_secrets(str(exc)[:300])

    async def _send_webhook(
        self,
        webhook_url: str,
        payload: dict,
    ) -> tuple[bool, str | None]:
        try:
            await validate_url_and_dns(webhook_url)
            transport = httpx.AsyncHTTPTransport()
            transport._pool._network_backend = SsrfSafeNetworkBackend()
            async with httpx.AsyncClient(
                transport=transport,
                timeout=httpx.Timeout(8.0),
                follow_redirects=False,
            ) as client:
                resp = await client.post(webhook_url, json=payload)
                if 200 <= resp.status_code < 300:
                    return True, None
                return False, f"Webhook returned HTTP {resp.status_code}"
        except SsrfError as exc:
            return False, f"Webhook blocked by SSRF policy: {exc}"
        except Exception as exc:
            return False, redact_secrets(str(exc)[:300])

    async def dispatch_event(
        self,
        db: AsyncSession,
        endpoint: MonitorEndpoint,
        event_type: AlertType,
        subject: str,
        message: str,
        incident: Incident | None = None,
    ) -> None:
        user = (
            await db.execute(select(User).where(User.id == endpoint.user_id))
        ).scalar_one_or_none()
        if not user:
            return

        pref = await NotificationRepository.get_or_create_preferences(
            db, user.id, default_email=user.email
        )

        # Check user subscription flags for event type
        if event_type == AlertType.DOWN and not pref.notify_on_down:
            return
        if event_type == AlertType.RECOVERED and not pref.notify_on_recovery:
            return
        if event_type == AlertType.HIGH_LATENCY and not pref.notify_on_high_latency:
            return
        if event_type == AlertType.REPEATED_FAILURE and not pref.notify_on_repeated_failure:
            return

        cooldown = (
            endpoint.config.alert_cooldown_seconds
            if endpoint.config
            else pref.alert_cooldown_seconds
        )
        in_cooldown = await self._is_in_cooldown(
            db, user.id, endpoint.id, event_type, cooldown
        )

        if in_cooldown:
            db.add(
                NotificationLog(
                    user_id=user.id,
                    endpoint_id=endpoint.id,
                    incident_id=incident.id if incident else None,
                    channel=NotificationChannel.IN_APP,
                    event_type=event_type,
                    recipient=user.email,
                    subject=subject[:255],
                    message=message,
                    status=NotificationStatus.SKIPPED_COOLDOWN,
                    error_detail=f"Suppressed by {cooldown}s alert cooldown",
                )
            )
            return

        # Always record an IN_APP notification log
        db.add(
            NotificationLog(
                user_id=user.id,
                endpoint_id=endpoint.id,
                incident_id=incident.id if incident else None,
                channel=NotificationChannel.IN_APP,
                event_type=event_type,
                recipient=user.email,
                subject=subject[:255],
                message=message,
                status=NotificationStatus.SENT,
            )
        )

        if pref.email_notifications_enabled:
            target_email = pref.alert_email or user.email
            ok, err = await self._send_email(target_email, subject, message)
            db.add(
                NotificationLog(
                    user_id=user.id,
                    endpoint_id=endpoint.id,
                    incident_id=incident.id if incident else None,
                    channel=NotificationChannel.EMAIL,
                    event_type=event_type,
                    recipient=target_email,
                    subject=subject[:255],
                    message=message,
                    status=NotificationStatus.SENT if ok else NotificationStatus.FAILED,
                    error_detail=err,
                )
            )

        if pref.webhook_notifications_enabled and pref.webhook_url:
            webhook_payload = {
                "event_type": event_type.value,
                "endpoint_id": endpoint.id,
                "endpoint_name": endpoint.name,
                "endpoint_url": endpoint.url,
                "incident_id": incident.id if incident else None,
                "subject": subject,
                "message": message,
                "timestamp": utc_now().isoformat(),
            }
            ok, err = await self._send_webhook(pref.webhook_url, webhook_payload)
            db.add(
                NotificationLog(
                    user_id=user.id,
                    endpoint_id=endpoint.id,
                    incident_id=incident.id if incident else None,
                    channel=NotificationChannel.WEBHOOK,
                    event_type=event_type,
                    recipient=pref.webhook_url[:255],
                    subject=subject[:255],
                    message=message,
                    status=NotificationStatus.SENT if ok else NotificationStatus.FAILED,
                    error_detail=err,
                )
            )

    async def send_test_notification(
        self,
        db: AsyncSession,
        user: User,
        channel: NotificationChannel,
    ) -> NotificationLog:
        pref = await NotificationRepository.get_or_create_preferences(
            db, user.id, default_email=user.email
        )
        subject = "[API Pulse] Test Alert Notification"
        message = "This is a test notification from API Pulse verifying your alert delivery channel."

        if channel == NotificationChannel.EMAIL:
            recipient = pref.alert_email or user.email
            ok, err = await self._send_email(recipient, subject, message)
        elif channel == NotificationChannel.WEBHOOK:
            if not pref.webhook_url:
                ok, err = False, "No webhook URL configured"
                recipient = "unconfigured"
            else:
                recipient = pref.webhook_url[:255]
                ok, err = await self._send_webhook(
                    pref.webhook_url,
                    {
                        "event_type": "TEST",
                        "subject": subject,
                        "message": message,
                        "timestamp": utc_now().isoformat(),
                    },
                )
        else:
            recipient = user.email
            ok, err = True, None

        log = NotificationLog(
            user_id=user.id,
            channel=channel,
            event_type=AlertType.RECOVERED,
            recipient=recipient,
            subject=subject,
            message=message,
            status=NotificationStatus.SENT if ok else NotificationStatus.FAILED,
            error_detail=err,
        )
        db.add(log)
        await db.commit()
        await db.refresh(log)
        return log


notification_service = NotificationService()
