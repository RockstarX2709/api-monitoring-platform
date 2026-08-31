import asyncio
import time
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func, desc
from app.core.config import settings
from app.db import database
from app.models.models import MonitorEndpoint, HealthCheckLog, IncidentAlert, EndpointStatus, AlertType

logger = logging.getLogger(__name__)

class PollingEngine:
    def __init__(self):
        self.is_running = False
        self._task: Optional[asyncio.Task] = None
        self.semaphore = asyncio.Semaphore(settings.POLLER_CONCURRENCY_LIMIT)

    async def check_endpoint(self, endpoint_id: str, db: Optional[AsyncSession] = None) -> Dict[str, Any]:
        """
        Executes a single HTTP check, measures microsecond latency, evaluates status,
        persists timeseries log, updates rolling uptime, and triggers incident alerts.
        """
        close_session = False
        if db is None:
            db = database.AsyncSessionLocal()
            close_session = True

        try:
            stmt = select(MonitorEndpoint).where(MonitorEndpoint.id == endpoint_id)
            res = await db.execute(stmt)
            endpoint = res.scalar_one_or_none()

            if not endpoint:
                return {"error": "Endpoint not found"}

            url = endpoint.url
            method = endpoint.http_method.upper()
            timeout = endpoint.timeout_seconds
            expected_status = endpoint.expected_status_code

            status_code: Optional[int] = None
            response_time_ms: Optional[float] = None
            is_success: bool = False
            error_message: Optional[str] = None

            # Execute HTTP ping
            start_time = time.perf_counter()
            try:
                async with httpx.AsyncClient(
                    timeout=httpx.Timeout(timeout, connect=5.0),
                    follow_redirects=True,
                    verify=False
                ) as client:
                    response = await client.request(method, url)
                    end_time = time.perf_counter()

                    status_code = response.status_code
                    response_time_ms = round((end_time - start_time) * 1000.0, 2)
                    is_success = (status_code == expected_status)
                    if not is_success:
                        error_message = f"Expected status {expected_status}, received {status_code}"
            except httpx.TimeoutException:
                end_time = time.perf_counter()
                response_time_ms = round((end_time - start_time) * 1000.0, 2)
                is_success = False
                error_message = f"Request timed out after {timeout}s"
            except Exception as e:
                end_time = time.perf_counter()
                response_time_ms = round((end_time - start_time) * 1000.0, 2)
                is_success = False
                error_message = f"Connection failed: {str(e)[:200]}"

            # Determine endpoint status
            previous_status = endpoint.current_status
            if is_success:
                if response_time_ms and response_time_ms >= settings.DEGRADED_LATENCY_THRESHOLD_MS:
                    new_status = EndpointStatus.DEGRADED
                else:
                    new_status = EndpointStatus.UP
            else:
                new_status = EndpointStatus.DOWN

            now = datetime.utcnow()

            # 1. Create HealthCheckLog
            log_entry = HealthCheckLog(
                endpoint_id=endpoint.id,
                timestamp=now,
                status_code=status_code,
                response_time_ms=response_time_ms,
                is_success=is_success,
                error_message=error_message
            )
            db.add(log_entry)

            # 2. Update Endpoint Current State
            endpoint.current_status = new_status
            endpoint.last_latency_ms = response_time_ms
            endpoint.last_status_code = status_code
            endpoint.last_error_message = error_message
            endpoint.last_checked_at = now
            endpoint.updated_at = now

            # 3. Calculate 24h Uptime Percentage
            since_24h = now - timedelta(hours=24)
            total_checks_stmt = select(func.count(HealthCheckLog.id)).where(
                HealthCheckLog.endpoint_id == endpoint.id,
                HealthCheckLog.timestamp >= since_24h
            )
            total_res = await db.execute(total_checks_stmt)
            total_count = (total_res.scalar() or 0) + 1 # Include current

            success_checks_stmt = select(func.count(HealthCheckLog.id)).where(
                HealthCheckLog.endpoint_id == endpoint.id,
                HealthCheckLog.timestamp >= since_24h,
                HealthCheckLog.is_success == True
            )
            success_res = await db.execute(success_checks_stmt)
            success_count = (success_res.scalar() or 0) + (1 if is_success else 0)

            endpoint.uptime_percentage_24h = round((success_count / total_count) * 100.0, 2)

            # 4. Handle Incident Alert Lifecycle
            if new_status == EndpointStatus.DOWN and previous_status != EndpointStatus.DOWN:
                # Trigger new outage alert
                alert = IncidentAlert(
                    endpoint_id=endpoint.id,
                    alert_type=AlertType.DOWN,
                    message=f"Service outage detected on {endpoint.name}: {error_message or 'HTTP check failed'}",
                    resolved=False,
                    started_at=now
                )
                db.add(alert)
            elif new_status == EndpointStatus.UP and previous_status == EndpointStatus.DOWN:
                # Auto-resolve existing active alerts
                active_alerts_stmt = select(IncidentAlert).where(
                    IncidentAlert.endpoint_id == endpoint.id,
                    IncidentAlert.resolved == False
                )
                active_res = await db.execute(active_alerts_stmt)
                active_alerts = active_res.scalars().all()
                for a in active_alerts:
                    a.resolved = True
                    a.resolved_at = now

                # Add recovery record
                recovery_alert = IncidentAlert(
                    endpoint_id=endpoint.id,
                    alert_type=AlertType.RECOVERED,
                    message=f"Service recovered on {endpoint.name}. Response latency: {response_time_ms}ms.",
                    resolved=True,
                    started_at=now,
                    resolved_at=now
                )
                db.add(recovery_alert)

            await db.commit()
            await db.refresh(endpoint)

            return {
                "endpoint_id": endpoint.id,
                "status": new_status.value,
                "status_code": status_code,
                "latency_ms": response_time_ms,
                "is_success": is_success,
                "error_message": error_message,
                "uptime_24h": endpoint.uptime_percentage_24h
            }
        except Exception as e:
            logger.error(f"[Poller] Error checking endpoint {endpoint_id}: {e}")
            return {"error": str(e)}
        finally:
            if close_session:
                await db.close()

    async def _safe_check(self, endpoint_id: str):
        async with self.semaphore:
            await self.check_endpoint(endpoint_id)

    async def poll_all_active_endpoints(self):
        """Fetches and concurrently polls all active registered endpoints."""
        async with database.AsyncSessionLocal() as db:
            stmt = select(MonitorEndpoint.id).where(MonitorEndpoint.is_active == True)
            res = await db.execute(stmt)
            endpoint_ids = res.scalars().all()

        if not endpoint_ids:
            return

        tasks = [self._safe_check(eid) for eid in endpoint_ids]
        await asyncio.gather(*tasks, return_exceptions=True)

    async def run_loop(self):
        logger.info("[Poller] Background polling loop started.")
        self.is_running = True
        while self.is_running:
            try:
                await self.poll_all_active_endpoints()
            except Exception as e:
                logger.error(f"[Poller] Polling cycle error: {e}")
            await asyncio.sleep(settings.DEFAULT_POLL_INTERVAL_SECONDS)

    def start(self):
        if settings.ENABLE_BACKGROUND_POLLER and not self.is_running:
            self._task = asyncio.create_task(self.run_loop())

    def stop(self):
        self.is_running = False
        if self._task and not self._task.done():
            self._task.cancel()

poller = PollingEngine()
