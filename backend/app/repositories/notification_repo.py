
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.models import NotificationLog, UserPreference


class NotificationRepository:
    @staticmethod
    async def get_or_create_preferences(
        db: AsyncSession,
        user_id: str,
        default_email: str | None = None,
    ) -> UserPreference:
        stmt = select(UserPreference).where(UserPreference.user_id == user_id)
        pref = (await db.execute(stmt)).scalar_one_or_none()
        if pref is None:
            pref = UserPreference(
                user_id=user_id,
                alert_email=default_email,
            )
            db.add(pref)
            await db.commit()
            await db.refresh(pref)
        return pref

    @staticmethod
    async def list_logs_for_user(
        db: AsyncSession,
        user_id: str,
        page: int = 1,
        page_size: int = 30,
    ) -> tuple[list[NotificationLog], int]:
        count_stmt = select(func.count(NotificationLog.id)).where(
            NotificationLog.user_id == user_id
        )
        total = (await db.execute(count_stmt)).scalar() or 0

        stmt = (
            select(NotificationLog)
            .where(NotificationLog.user_id == user_id)
            .order_by(desc(NotificationLog.created_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        items = list((await db.execute(stmt)).scalars().all())
        return items, total
