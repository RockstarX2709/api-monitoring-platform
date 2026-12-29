from datetime import datetime, timedelta

from sqlalchemy import case, desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import utc_now
from app.models.models import (
    EndpointStatus,
    HealthCheckLog,
    Incident,
    IncidentStatus,
    MonitorEndpoint,
)


class AnalyticsRepository:
    @staticmethod
    async def get_user_summary_counts(
        db: AsyncSession,
        user_id: str,
    ) -> dict[str, float | int]:
        ep_stmt = select(
            func.count(MonitorEndpoint.id),
            func.sum(case((MonitorEndpoint.current_status == EndpointStatus.UP, 1), else_=0)),
            func.sum(case((MonitorEndpoint.current_status == EndpointStatus.DEGRADED, 1), else_=0)),
            func.sum(case((MonitorEndpoint.current_status == EndpointStatus.DOWN, 1), else_=0)),
            func.sum(case((MonitorEndpoint.current_status == EndpointStatus.PENDING, 1), else_=0)),
            func.avg(MonitorEndpoint.uptime_percentage_24h),
            func.avg(MonitorEndpoint.last_latency_ms),
        ).where(MonitorEndpoint.user_id == user_id)
        ep_row = (await db.execute(ep_stmt)).one()

        open_count = (
            await db.execute(
                select(func.count(Incident.id)).where(
                    Incident.user_id == user_id,
                    Incident.status == IncidentStatus.OPEN,
                )
            )
        ).scalar() or 0

        ack_count = (
            await db.execute(
                select(func.count(Incident.id)).where(
                    Incident.user_id == user_id,
                    Incident.status == IncidentStatus.ACKNOWLEDGED,
                )
            )
        ).scalar() or 0

        total_checks = (
            await db.execute(
                select(func.count(HealthCheckLog.id))
                .join(MonitorEndpoint, HealthCheckLog.endpoint_id == MonitorEndpoint.id)
                .where(MonitorEndpoint.user_id == user_id)
            )
        ).scalar() or 0

        since_24h = utc_now() - timedelta(hours=24)
        lat_stmt = (
            select(HealthCheckLog.response_time_ms)
            .join(MonitorEndpoint, HealthCheckLog.endpoint_id == MonitorEndpoint.id)
            .where(
                MonitorEndpoint.user_id == user_id,
                HealthCheckLog.timestamp >= since_24h,
                HealthCheckLog.response_time_ms.is_not(None),
            )
            .order_by(HealthCheckLog.response_time_ms.asc())
            .limit(5000)
        )
        latencies = [r[0] for r in (await db.execute(lat_stmt)).all() if r[0] is not None]
        p95 = percentile(latencies, 95)

        total = int(ep_row[0] or 0)
        return {
            "total_endpoints": total,
            "healthy_endpoints": int(ep_row[1] or 0),
            "degraded_endpoints": int(ep_row[2] or 0),
            "down_endpoints": int(ep_row[3] or 0),
            "pending_endpoints": int(ep_row[4] or 0),
            "global_uptime_24h": round(float(ep_row[5] or 100.0), 2) if total > 0 else 100.0,
            "average_latency_ms": round(float(ep_row[6] or 0.0), 1),
            "p95_latency_ms": round(p95, 1),
            "active_incidents_count": int(open_count + ack_count),
            "open_incidents_count": int(open_count),
            "acknowledged_incidents_count": int(ack_count),
            "total_checks_recorded": int(total_checks),
        }

    @staticmethod
    async def get_endpoint_logs_paginated(
        db: AsyncSession,
        endpoint_id: str,
        page: int = 1,
        page_size: int = 25,
    ) -> tuple[list[HealthCheckLog], int]:
        total = (
            await db.execute(
                select(func.count(HealthCheckLog.id)).where(
                    HealthCheckLog.endpoint_id == endpoint_id
                )
            )
        ).scalar() or 0

        stmt = (
            select(HealthCheckLog)
            .where(HealthCheckLog.endpoint_id == endpoint_id)
            .order_by(desc(HealthCheckLog.timestamp))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list((await db.execute(stmt)).scalars().all())
        return items, total

    @staticmethod
    async def get_endpoint_window_logs(
        db: AsyncSession,
        endpoint_id: str,
        since: datetime,
        max_points: int = 500,
    ) -> list[HealthCheckLog]:
        # Count rows in window first to avoid loading huge histories into memory
        total_in_window = (
            await db.execute(
                select(func.count(HealthCheckLog.id)).where(
                    HealthCheckLog.endpoint_id == endpoint_id,
                    HealthCheckLog.timestamp >= since,
                )
            )
        ).scalar() or 0

        if total_in_window <= max_points:
            stmt = (
                select(HealthCheckLog)
                .where(
                    HealthCheckLog.endpoint_id == endpoint_id,
                    HealthCheckLog.timestamp >= since,
                )
                .order_by(HealthCheckLog.timestamp.asc())
            )
            return list((await db.execute(stmt)).scalars().all())

        # Fetch latest max_points and reverse in Python to chronological order
        stmt = (
            select(HealthCheckLog)
            .where(
                HealthCheckLog.endpoint_id == endpoint_id,
                HealthCheckLog.timestamp >= since,
            )
            .order_by(desc(HealthCheckLog.timestamp))
            .limit(max_points)
        )
        rows = list((await db.execute(stmt)).scalars().all())
        rows.reverse()
        return rows

    @staticmethod
    async def get_user_window_logs(
        db: AsyncSession,
        user_id: str,
        since: datetime,
        max_rows: int = 5000,
    ) -> list[tuple[HealthCheckLog, str]]:
        stmt = (
            select(HealthCheckLog, MonitorEndpoint.name)
            .join(MonitorEndpoint, HealthCheckLog.endpoint_id == MonitorEndpoint.id)
            .where(
                MonitorEndpoint.user_id == user_id,
                HealthCheckLog.timestamp >= since,
            )
            .order_by(desc(HealthCheckLog.timestamp))
            .limit(max_rows)
        )
        rows = list((await db.execute(stmt)).all())
        rows.reverse()
        return [(r[0], r[1]) for r in rows]


def percentile(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return float(sorted_values[0])
    k = (len(sorted_values) - 1) * (pct / 100.0)
    f = int(k)
    c = min(f + 1, len(sorted_values) - 1)
    if f == c:
        return float(sorted_values[f])
    return float(sorted_values[f] * (c - k) + sorted_values[c] * (k - f))
