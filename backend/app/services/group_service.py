"""
Group management and membership lookups.
"""
from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Group, GroupMember
from app.services.errors import NotFound


class GroupService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list(self) -> list[tuple[Group, list[str]]]:
        groups = (await self.session.scalars(select(Group).order_by(Group.name))).all()
        members = (await self.session.execute(select(GroupMember.group_id, GroupMember.user_id))).all()
        by_group: dict[str, list[str]] = {}
        for group_id, user_id in members:
            by_group.setdefault(group_id, []).append(user_id)
        return [(g, by_group.get(g.id, [])) for g in groups]

    async def save(self, group_id: str | None, name: str, description: str, member_ids: list[str]) -> Group:
        group = await self.session.get(Group, group_id) if group_id else Group()
        if group is None:
            raise NotFound("Group not found")
        group.name, group.description = name, description
        self.session.add(group)
        await self.session.flush()
        await self.session.execute(delete(GroupMember).where(GroupMember.group_id == group.id))
        self.session.add_all(GroupMember(group_id=group.id, user_id=uid) for uid in set(member_ids))
        await self.session.commit()
        return group

    async def delete(self, group_id: str) -> None:
        group = await self.session.get(Group, group_id)
        if group:
            await self.session.delete(group)
            await self.session.commit()

    async def group_ids_of(self, user_id: str) -> set[str]:
        rows = await self.session.scalars(select(GroupMember.group_id).where(GroupMember.user_id == user_id))
        return set(rows.all())
