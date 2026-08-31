from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import func, desc
from app.models.models import MonitorEndpoint, HealthCheckLog, IncidentAlert, EndpointStatus
from app.models.schemas import DashboardSummary, LatencyPoint, EndpointDetailResponse, EndpointResponse

class MetricsService:
    @staticmethod
    async def get_dashboard_summary(db: AsyncSession, user_id: Optional[str] = None) -> DashboardSummary:
        """Calculates global high-level KPI metrics across monitored services."""
        base_query = select(MonitorEndpoint)
        if user_id:
            base_query = base_query.where(MonitorEndpoint.user_id == user_id)

        res = await db.execute(base_query)
        endpoints = res.scalars().all()

        total = len(endpoints)
        healthy = sum(1 for e in endpoints if e.current_status == EndpointStatus.UP)
        degraded = sum(1 for e in endpoints if e.current_status == EndpointStatus.DEGRADED)
        down = sum(1 for e in endpoints if e.current_status == EndpointStatus.DOWN)

        # Global average uptime
        global_uptime = round(sum(e.uptime_percentage_24h for e in endpoints) / total, 2) if total > 0 else 100.0

        # Average latency for active endpoints
        latencies = [e.last_latency_ms for e in endpoints if e.last_latency_ms is not None]
        avg_latency = round(sum(latencies) / len(latencies), 1) if latencies else 0.0

        # Active incidents
        alert_stmt = select(func.count(IncidentAlert.id)).where(IncidentAlert.resolved == False)
        alert_res = await db.execute(alert_stmt)
        active_incidents = alert_res.scalar() or 0

        # Total checks in DB
        logs_stmt = select(func.count(HealthCheckLog.id))
        logs_res = await db.execute(logs_stmt)
        total_checks = logs_res.scalar() or 0

        return DashboardSummary(
            total_endpoints=total,
            healthy_endpoints=healthy,
            degraded_endpoints=degraded,
            down_endpoints=down,
            global_uptime_24h=global_uptime,
            average_latency_ms=avg_latency,
            active_incidents_count=active_incidents,
            total_checks_recorded=total_checks
        )

    @staticmethod
    async def get_endpoint_detail(db: AsyncSession, endpoint: MonitorEndpoint, hours: int = 24) -> EndpointDetailResponse:
        """Fetches historical latency timeseries data and statistical distribution."""
        since = datetime.utcnow() - timedelta(hours=hours)

        logs_stmt = (
            select(HealthCheckLog)
            .where(HealthCheckLog.endpoint_id == endpoint.id, HealthCheckLog.timestamp >= since)
            .order_by(HealthCheckLog.timestamp.asc())
        )
        res = await db.execute(logs_stmt)
        logs = res.scalars().all()

        latency_history: List[LatencyPoint] = []
        valid_latencies: List[float] = []

        for log in logs:
            lat = log.response_time_ms or 0.0
            if log.response_time_ms is not None:
                valid_latencies.append(log.response_time_ms)
            latency_history.append(LatencyPoint(
                timestamp=log.timestamp.strftime("%H:%M:%S"),
                latency_ms=lat,
                status_code=log.status_code,
                is_success=log.is_success
            ))

        total_checks = len(logs)
        avg_lat = round(sum(valid_latencies) / len(valid_latencies), 1) if valid_latencies else (endpoint.last_latency_ms or 0.0)
        min_lat = round(min(valid_latencies), 1) if valid_latencies else (endpoint.last_latency_ms or 0.0)
        max_lat = round(max(valid_latencies), 1) if valid_latencies else (endpoint.last_latency_ms or 0.0)

        # Recent 10 logs
        recent_stmt = (
            select(HealthCheckLog)
            .where(HealthCheckLog.endpoint_id == endpoint.id)
            .order_by(desc(HealthCheckLog.timestamp))
            .limit(10)
        )
        recent_res = await db.execute(recent_stmt)
        recent_logs = recent_res.scalars().all()

        endpoint_resp = EndpointResponse.from_orm(endpoint)
        endpoint_resp.recent_logs = [log for log in recent_logs]

        return EndpointDetailResponse(
            endpoint=endpoint_resp,
            latency_history_24h=latency_history,
            uptime_percentage=endpoint.uptime_percentage_24h,
            total_checks_24h=total_checks,
            avg_latency_24h_ms=avg_lat,
            min_latency_24h_ms=min_lat,
            max_latency_24h_ms=max_lat
        )

metrics_service = MetricsService()
