"""
Announcement management and live delivery to connected users.
"""
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Announcement
from app.models.base import utcnow
from app.services.errors import NotFound
from app.services.event_bus import event_bus


class AnnouncementService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_all(self) -> list[Announcement]:
        return list((await self.session.scalars(select(Announcement).order_by(Announcement.created_at.desc()))).all())

    async def list_active(self) -> list[Announcement]:
        query = (
            select(Announcement)
            .where(Announcement.active.is_(True))
            .where(or_(Announcement.expires_at.is_(None), Announcement.expires_at > utcnow()))
            .order_by(Announcement.created_at.desc())
        )
        return list((await self.session.scalars(query)).all())

    async def save(self, announcement_id: str | None, data: dict) -> Announcement:
        item = await self.session.get(Announcement, announcement_id) if announcement_id else Announcement()
        if item is None:
            raise NotFound("Announcement not found")
        for field in ("title", "body", "level", "active", "expires_at"):
            if field in data:
                setattr(item, field, data[field])
        self.session.add(item)
        await self.session.commit()
        await event_bus.broadcast({"type": "announcements_changed"})
        return item

    async def delete(self, announcement_id: str) -> None:
        item = await self.session.get(Announcement, announcement_id)
        if item:
            await self.session.delete(item)
            await self.session.commit()
            await event_bus.broadcast({"type": "announcements_changed"})
