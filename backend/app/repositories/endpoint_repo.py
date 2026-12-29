import json

from sqlalchemy import desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.security import utc_now
from app.models.models import (
    CircuitState,
    EndpointStatus,
    MonitorEndpoint,
    MonitoringConfig,
)
from app.models.schemas import EndpointCreate, EndpointUpdate


class EndpointRepository:
    @staticmethod
    async def create(
        db: AsyncSession,
        user_id: str,
        payload: EndpointCreate,
    ) -> MonitorEndpoint:
        endpoint = MonitorEndpoint(
            user_id=user_id,
            name=payload.name.strip(),
            url=payload.url,
            http_method=payload.http_method.upper(),
            request_headers_json=json.dumps(payload.request_headers) if payload.request_headers else None,
            request_body=payload.request_body,
            expected_status_code=payload.expected_status_code,
            check_interval_seconds=payload.check_interval_seconds,
            timeout_seconds=payload.timeout_seconds,
            degraded_threshold_ms=payload.degraded_threshold_ms,
            is_active=True,
            current_status=EndpointStatus.PENDING,
            circuit_state=CircuitState.CLOSED,
            next_check_at=utc_now(),
            uptime_percentage_24h=100.0,
        )
        db.add(endpoint)
        await db.flush()

        cfg_data = payload.config.model_dump() if payload.config else {}
        config = MonitoringConfig(endpoint_id=endpoint.id, **cfg_data)
        db.add(config)
        await db.commit()

        return await EndpointRepository.get_by_id_for_user(db, endpoint.id, user_id)  # type: ignore[return-value]

    @staticmethod
    async def get_by_id(db: AsyncSession, endpoint_id: str) -> MonitorEndpoint | None:
        stmt = (
            select(MonitorEndpoint)
            .options(selectinload(MonitorEndpoint.config))
            .where(MonitorEndpoint.id == endpoint_id)
        )
        res = await db.execute(stmt)
        return res.scalar_one_or_none()

    @staticmethod
    async def get_by_id_for_user(
        db: AsyncSession,
        endpoint_id: str,
        user_id: str,
    ) -> MonitorEndpoint | None:
        stmt = (
            select(MonitorEndpoint)
            .options(selectinload(MonitorEndpoint.config))
            .where(
                MonitorEndpoint.id == endpoint_id,
                MonitorEndpoint.user_id == user_id,
            )
        )
        res = await db.execute(stmt)
        return res.scalar_one_or_none()

    @staticmethod
    async def list_for_user(
        db: AsyncSession,
        user_id: str,
        search: str | None = None,
        status_filter: EndpointStatus | None = None,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[list[MonitorEndpoint], int]:
        filters = [MonitorEndpoint.user_id == user_id]
        if search:
            term = f"%{search.strip()}%"
            filters.append(or_(MonitorEndpoint.name.ilike(term), MonitorEndpoint.url.ilike(term)))
        if status_filter is not None:
            filters.append(MonitorEndpoint.current_status == status_filter)
        if is_active is not None:
            filters.append(MonitorEndpoint.is_active == is_active)

        count_stmt = select(func.count(MonitorEndpoint.id)).where(*filters)
        total = (await db.execute(count_stmt)).scalar() or 0

        stmt = (
            select(MonitorEndpoint)
            .options(selectinload(MonitorEndpoint.config))
            .where(*filters)
            .order_by(desc(MonitorEndpoint.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list((await db.execute(stmt)).scalars().all())
        return items, total

    @staticmethod
    async def update(
        db: AsyncSession,
        endpoint: MonitorEndpoint,
        payload: EndpointUpdate,
    ) -> MonitorEndpoint:
        if payload.name is not None:
            endpoint.name = payload.name.strip()
        if payload.url is not None:
            endpoint.url = payload.url
        if payload.http_method is not None:
            endpoint.http_method = payload.http_method.upper()
        if payload.request_headers is not None:
            endpoint.request_headers_json = json.dumps(payload.request_headers)
        if payload.request_body is not None:
            endpoint.request_body = payload.request_body
        if payload.expected_status_code is not None:
            endpoint.expected_status_code = payload.expected_status_code
        if payload.check_interval_seconds is not None:
            endpoint.check_interval_seconds = payload.check_interval_seconds
        if payload.timeout_seconds is not None:
            endpoint.timeout_seconds = payload.timeout_seconds
        if payload.degraded_threshold_ms is not None:
            endpoint.degraded_threshold_ms = payload.degraded_threshold_ms
        if payload.is_active is not None:
            endpoint.is_active = payload.is_active
            if payload.is_active:
                endpoint.next_check_at = utc_now()

        if payload.config is not None:
            if endpoint.config is None:
                endpoint.config = MonitoringConfig(endpoint_id=endpoint.id)
                db.add(endpoint.config)
            for field, val in payload.config.model_dump(exclude_none=True).items():
                setattr(endpoint.config, field, val)

        endpoint.updated_at = utc_now()
        await db.commit()
        return await EndpointRepository.get_by_id_for_user(db, endpoint.id, endpoint.user_id)  # type: ignore[return-value]

    @staticmethod
    async def delete(db: AsyncSession, endpoint: MonitorEndpoint) -> None:
        await db.delete(endpoint)
        await db.commit()

    @staticmethod
    def parse_headers(endpoint: MonitorEndpoint) -> dict[str, str] | None:
        if not endpoint.request_headers_json:
            return None
        try:
            data = json.loads(endpoint.request_headers_json)
            if isinstance(data, dict):
                return {str(k): str(v) for k, v in data.items()}
        except Exception:
            pass
        return None
