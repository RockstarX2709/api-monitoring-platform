
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import (
    Incident,
    IncidentStatus,
    MonitorEndpoint,
)


class IncidentRepository:
    @staticmethod
    async def get_active_incident(
        db: AsyncSession,
        endpoint_id: str,
    ) -> Incident | None:
        stmt = (
            select(Incident)
            .where(
                Incident.endpoint_id == endpoint_id,
                Incident.status.in_([IncidentStatus.OPEN, IncidentStatus.ACKNOWLEDGED]),
            )
            .order_by(desc(Incident.started_at))
            .limit(1)
        )
        res = await db.execute(stmt)
        return res.scalar_one_or_none()

    @staticmethod
    async def get_by_id_for_user(
        db: AsyncSession,
        incident_id: str,
        user_id: str,
    ) -> Incident | None:
        stmt = select(Incident).where(
            Incident.id == incident_id,
            Incident.user_id == user_id,
        )
        res = await db.execute(stmt)
        return res.scalar_one_or_none()

    @staticmethod
    async def list_for_user(
        db: AsyncSession,
        user_id: str,
        status_filter: IncidentStatus | None = None,
        endpoint_id: str | None = None,
        page: int = 1,
        page_size: int = 25,
    ) -> tuple[list[tuple[Incident, str, str]], int]:
        filters = [Incident.user_id == user_id]
        if status_filter is not None:
            filters.append(Incident.status == status_filter)
        if endpoint_id is not None:
            filters.append(Incident.endpoint_id == endpoint_id)

        count_stmt = select(func.count(Incident.id)).where(*filters)
        total = (await db.execute(count_stmt)).scalar() or 0

        stmt = (
            select(Incident, MonitorEndpoint.name, MonitorEndpoint.url)
            .join(MonitorEndpoint, Incident.endpoint_id == MonitorEndpoint.id)
            .where(*filters)
            .order_by(desc(Incident.started_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = list((await db.execute(stmt)).all())
        return [(row[0], row[1], row[2]) for row in rows], total

    @staticmethod
    async def list_for_endpoint(
        db: AsyncSession,
        endpoint_id: str,
        limit: int = 20,
    ) -> list[Incident]:
        stmt = (
            select(Incident)
            .where(Incident.endpoint_id == endpoint_id)
            .order_by(desc(Incident.started_at))
            .limit(limit)
        )
        return list((await db.execute(stmt)).scalars().all())
