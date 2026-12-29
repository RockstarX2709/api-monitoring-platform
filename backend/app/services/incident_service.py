
from datetime import UTC

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import utc_now
from app.models.models import (
    AlertType,
    EndpointStatus,
    FailureCategory,
    Incident,
    IncidentSeverity,
    IncidentStatus,
    MonitorEndpoint,
)
from app.repositories.incident_repo import IncidentRepository
from app.services.notification_service import notification_service
from app.services.websocket_manager import ws_manager


class IncidentService:
    """Manages incident lifecycle, deduplication, recovery detection, and alert dispatch."""

    @staticmethod
    def _ensure_utc(dt):
        if dt is None:
            return None
        if dt.tzinfo is None:
            return dt.replace(tzinfo=UTC)
        return dt

    async def process_check_outcome(
        self,
        db: AsyncSession,
        endpoint: MonitorEndpoint,
        previous_status: EndpointStatus,
        new_status: EndpointStatus,
        failure_category: FailureCategory,
        error_message: str | None,
        latency_ms: float | None,
    ) -> Incident | None:
        now = utc_now()
        failure_threshold = endpoint.config.failure_threshold if endpoint.config else 2
        recovery_threshold = endpoint.config.recovery_threshold if endpoint.config else 1

        active_incident = await IncidentRepository.get_active_incident(db, endpoint.id)

        # Case 1: Endpoint is DOWN
        if new_status == EndpointStatus.DOWN:
            if active_incident is not None:
                # Deduplicate: increment failure_count on existing OPEN/ACKNOWLEDGED incident
                active_incident.failure_count += 1
                active_incident.failure_category = failure_category
                if error_message:
                    active_incident.message = error_message

                # Escalate notification on repeated failure milestones
                if active_incident.failure_count in (5, 10, 25, 50):
                    await notification_service.dispatch_event(
                        db=db,
                        endpoint=endpoint,
                        event_type=AlertType.REPEATED_FAILURE,
                        subject=f"[CRITICAL] Repeated failures ({active_incident.failure_count}x) on {endpoint.name}",
                        message=(
                            f"Endpoint {endpoint.name} ({endpoint.url}) has failed "
                            f"{active_incident.failure_count} consecutive checks. "
                            f"Latest error ({failure_category.value}): {error_message or 'Check failed'}"
                        ),
                        incident=active_incident,
                    )

                await ws_manager.send_to_user(
                    endpoint.user_id,
                    "incident_updated",
                    {
                        "id": active_incident.id,
                        "endpoint_id": endpoint.id,
                        "status": active_incident.status.value,
                        "failure_count": active_incident.failure_count,
                    },
                )
                return active_incident

            # Create new incident only once consecutive_failures meets failure_threshold
            if endpoint.consecutive_failures >= failure_threshold:
                incident = Incident(
                    endpoint_id=endpoint.id,
                    user_id=endpoint.user_id,
                    status=IncidentStatus.OPEN,
                    severity=IncidentSeverity.CRITICAL,
                    alert_type=AlertType.DOWN,
                    title=f"Outage detected: {endpoint.name}",
                    message=error_message or f"Endpoint failed health check ({failure_category.value})",
                    failure_category=failure_category,
                    failure_count=endpoint.consecutive_failures,
                    started_at=now,
                    last_notified_at=now,
                )
                db.add(incident)
                await db.flush()

                await notification_service.dispatch_event(
                    db=db,
                    endpoint=endpoint,
                    event_type=AlertType.DOWN,
                    subject=f"[DOWN] {endpoint.name} is unreachable",
                    message=(
                        f"Service outage detected on {endpoint.name} ({endpoint.url}). "
                        f"Reason ({failure_category.value}): {incident.message}"
                    ),
                    incident=incident,
                )

                await ws_manager.send_to_user(
                    endpoint.user_id,
                    "incident_created",
                    {
                        "id": incident.id,
                        "endpoint_id": endpoint.id,
                        "endpoint_name": endpoint.name,
                        "status": incident.status.value,
                        "severity": incident.severity.value,
                        "title": incident.title,
                        "started_at": incident.started_at.isoformat(),
                    },
                )
                return incident
            return None

        # Case 2: Endpoint is DEGRADED (high latency)
        if new_status == EndpointStatus.DEGRADED:
            if previous_status != EndpointStatus.DEGRADED:
                await notification_service.dispatch_event(
                    db=db,
                    endpoint=endpoint,
                    event_type=AlertType.HIGH_LATENCY,
                    subject=f"[WARNING] High latency on {endpoint.name} ({latency_ms}ms)",
                    message=(
                        f"Endpoint {endpoint.name} ({endpoint.url}) responded in {latency_ms}ms, "
                        f"exceeding the {endpoint.degraded_threshold_ms}ms threshold."
                    ),
                    incident=active_incident,
                )
            return active_incident

        # Case 3: Endpoint is UP -> check recovery
        if new_status == EndpointStatus.UP and active_incident is not None:
            if endpoint.consecutive_successes >= recovery_threshold:
                started = self._ensure_utc(active_incident.started_at) or now
                duration = round(max(0.0, (now - started).total_seconds()), 2)
                active_incident.status = IncidentStatus.RESOLVED
                active_incident.resolved_at = now
                active_incident.duration_seconds = duration

                await notification_service.dispatch_event(
                    db=db,
                    endpoint=endpoint,
                    event_type=AlertType.RECOVERED,
                    subject=f"[RECOVERED] {endpoint.name} is back UP",
                    message=(
                        f"Service {endpoint.name} ({endpoint.url}) recovered after "
                        f"{duration:.1f}s. Current latency: {latency_ms or 0:.1f}ms."
                    ),
                    incident=active_incident,
                )

                await ws_manager.send_to_user(
                    endpoint.user_id,
                    "incident_updated",
                    {
                        "id": active_incident.id,
                        "endpoint_id": endpoint.id,
                        "endpoint_name": endpoint.name,
                        "status": IncidentStatus.RESOLVED.value,
                        "resolved_at": now.isoformat(),
                        "duration_seconds": duration,
                    },
                )
                return active_incident

        return None


incident_service = IncidentService()
