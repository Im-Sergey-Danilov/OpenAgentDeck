"""
Knowledge bases: list, create, share, upload files for indexing, remove files, re-index and test searches.
"""
from datetime import datetime

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, active_user
from app.models import KnowledgeBase, Role, User
from app.services.file_service import FileService
from app.services.group_service import GroupService
from app.services.knowledge.indexer import knowledge_indexer
from app.services.knowledge.knowledge_service import KnowledgeService
from app.services.knowledge.search import KnowledgeSearch
from app.services.memory.embedder import knowledge_embedder
from app.services.settings_service import settings_service

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


class BaseIn(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str = ""
    visibility: str = "private"
    group_ids: list[str] = []


class BasePatch(BaseModel):
    name: str | None = None
    description: str | None = None
    visibility: str | None = None
    group_ids: list[str] | None = None


class FileOut(BaseModel):
    id: str
    filename: str
    status: str
    error: str
    chunks: int
    created_at: datetime

    model_config = {"from_attributes": True}


def _out(base: KnowledgeBase, user: User, files: int = 0) -> dict:
    return {"id": base.id, "name": base.name, "description": base.description, "visibility": base.visibility,
            "group_ids": base.group_ids or [], "files": files, "mine": base.owner_id == user.id,
            "can_edit": KnowledgeService.can_edit(user, base), "updated_at": base.updated_at}


@router.get("")
async def list_bases(user: User = Depends(active_user), session: AsyncSession = Session):
    service = KnowledgeService(session)
    bases = await service.readable(user)
    counts = await service.file_counts([b.id for b in bases])
    return {
        "enabled": bool(settings_service.get("knowledge", "enabled")),
        "can_create": service.can_create(user),
        "semantic": bool(knowledge_embedder.model()),
        "bases": [_out(b, user, counts.get(b.id, 0)) for b in bases],
    }


@router.get("/groups")
async def shareable_groups(user: User = Depends(active_user), session: AsyncSession = Session):
    groups = [g for g, _ in await GroupService(session).list()]
    if not user.has_role(Role.ADMIN):
        mine = await GroupService(session).group_ids_of(user.id)
        groups = [g for g in groups if g.id in mine]
    return [{"id": g.id, "name": g.name} for g in groups] if user.has_role(Role.POWER_USER) else []


@router.post("")
async def create_base(body: BaseIn, user: User = Depends(active_user), session: AsyncSession = Session):
    base = await KnowledgeService(session).create(user, body.name, body.description, body.visibility, body.group_ids)
    return _out(base, user)


@router.patch("/{base_id}")
async def update_base(base_id: str, body: BasePatch, user: User = Depends(active_user), session: AsyncSession = Session):
    base = await KnowledgeService(session).update(user, base_id, body.model_dump(exclude_unset=True))
    return _out(base, user)


@router.delete("/{base_id}")
async def delete_base(base_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    await KnowledgeService(session).delete(user, base_id)
    return {"ok": True}


@router.get("/{base_id}/files", response_model=list[FileOut])
async def list_files(base_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    base = await KnowledgeService(session).get(user, base_id)
    return await KnowledgeService(session).files(base.id)


@router.post("/{base_id}/files", response_model=FileOut)
async def upload_file(base_id: str, file: UploadFile = File(...), user: User = Depends(active_user),
                      session: AsyncSession = Session):
    service = KnowledgeService(session)
    base = await service.get(user, base_id, edit=True)
    stored = await FileService(session).upload(user, file.filename or "file", await file.read(), None, file.content_type)
    item = await service.add_file(base, stored)
    knowledge_indexer.schedule(item.id)
    return item


@router.delete("/{base_id}/files/{file_id}")
async def delete_file(base_id: str, file_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    await KnowledgeService(session).remove_file(user, base_id, file_id)
    return {"ok": True}


@router.post("/{base_id}/reindex")
async def reindex(base_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    base = await KnowledgeService(session).get(user, base_id, edit=True)
    return {"files": await knowledge_indexer.reindex_base(base.id)}


@router.get("/{base_id}/search")
async def search(base_id: str, q: str, user: User = Depends(active_user), session: AsyncSession = Session):
    base = await KnowledgeService(session).get(user, base_id)
    return await KnowledgeSearch(session).search([base.id], q, int(settings_service.get("knowledge", "top_k")))
