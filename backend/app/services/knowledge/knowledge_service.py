"""
Knowledge bases: who may see and edit them, creating, changing and deleting them, and their files.
"""
from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import KnowledgeBase, KnowledgeFile, Role, StoredFile, User
from app.services.errors import BadRequest, Forbidden, NotFound
from app.services.group_service import GroupService
from app.services.settings_service import settings_service

VISIBILITIES = ("private", "groups", "public")


class KnowledgeService:
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def can_create(user: User) -> bool:
        cfg = settings_service.section("knowledge")
        return bool(cfg["enabled"] and (cfg["users_can_create"] or user.has_role(Role.POWER_USER)))

    @staticmethod
    def can_edit(user: User, base: KnowledgeBase) -> bool:
        return base.owner_id == user.id or user.has_role(Role.ADMIN)

    async def readable(self, user: User) -> list[KnowledgeBase]:
        groups = await GroupService(self.session).group_ids_of(user.id)
        bases = (await self.session.scalars(select(KnowledgeBase).order_by(KnowledgeBase.name))).all()
        return [b for b in bases if b.owner_id == user.id or b.visibility == "public"
                or (b.visibility == "groups" and groups & set(b.group_ids or []))]

    async def get(self, user: User, base_id: str, edit: bool = False) -> KnowledgeBase:
        base = next((b for b in await self.readable(user) if b.id == base_id), None)
        if not base:
            raise NotFound("Knowledge base not found")
        if edit and not self.can_edit(user, base):
            raise Forbidden("Only the owner or an admin can change this knowledge base")
        return base

    def _check_sharing(self, user: User, visibility: str) -> None:
        if visibility not in VISIBILITIES:
            raise BadRequest("Unknown visibility")
        if visibility != "private" and not user.has_role(Role.POWER_USER):
            raise Forbidden("Only power users and admins can share knowledge bases")

    async def create(self, user: User, name: str, description: str, visibility: str, group_ids: list[str]) -> KnowledgeBase:
        if not self.can_create(user):
            raise Forbidden("You cannot create knowledge bases")
        self._check_sharing(user, visibility)
        base = KnowledgeBase(owner_id=user.id, name=name.strip()[:255] or "Knowledge", description=description.strip(),
                             visibility=visibility, group_ids=group_ids if visibility == "groups" else [])
        self.session.add(base)
        await self.session.commit()
        return base

    async def update(self, user: User, base_id: str, data: dict) -> KnowledgeBase:
        base = await self.get(user, base_id, edit=True)
        if "visibility" in data:
            self._check_sharing(user, data["visibility"])
            base.visibility = data["visibility"]
        for key in ("name", "description", "group_ids"):
            if data.get(key) is not None:
                setattr(base, key, data[key])
        if base.visibility != "groups":
            base.group_ids = []
        await self.session.commit()
        return base

    async def delete(self, user: User, base_id: str) -> None:
        base = await self.get(user, base_id, edit=True)
        file_ids = (await self.session.scalars(select(KnowledgeFile.file_id).where(KnowledgeFile.base_id == base.id))).all()
        await self.session.delete(base)
        await self.session.execute(delete(StoredFile).where(StoredFile.id.in_(file_ids), StoredFile.chat_id.is_(None)))
        await self.session.commit()

    async def files(self, base_id: str) -> list[KnowledgeFile]:
        statement = select(KnowledgeFile).where(KnowledgeFile.base_id == base_id).order_by(KnowledgeFile.created_at.desc())
        return list((await self.session.scalars(statement)).all())

    async def file_counts(self, base_ids: list[str]) -> dict[str, int]:
        statement = (select(KnowledgeFile.base_id, func.count()).where(KnowledgeFile.base_id.in_(base_ids))
                     .group_by(KnowledgeFile.base_id))
        return dict((await self.session.execute(statement)).all())

    async def add_file(self, base: KnowledgeBase, stored: StoredFile) -> KnowledgeFile:
        item = KnowledgeFile(base_id=base.id, file_id=stored.id, filename=stored.filename, status="indexing")
        self.session.add(item)
        await self.session.commit()
        return item

    async def remove_file(self, user: User, base_id: str, knowledge_file_id: str) -> None:
        await self.get(user, base_id, edit=True)
        item = await self.session.get(KnowledgeFile, knowledge_file_id)
        if not item or item.base_id != base_id:
            raise NotFound("File not found")
        stored = await self.session.get(StoredFile, item.file_id)
        await self.session.delete(item)
        if stored and stored.chat_id is None:
            await self.session.delete(stored)
        await self.session.commit()
