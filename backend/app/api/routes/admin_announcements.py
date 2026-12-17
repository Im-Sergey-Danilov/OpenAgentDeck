"""
Admin: announcement CRUD.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, admin_user
from app.schemas.admin import AnnouncementIn, AnnouncementOut
from app.services.announcement_service import AnnouncementService

router = APIRouter(prefix="/api/admin/announcements", tags=["admin"], dependencies=[Depends(admin_user)])


@router.get("", response_model=list[AnnouncementOut])
async def list_all(session: AsyncSession = Session):
    return await AnnouncementService(session).list_all()


@router.post("", response_model=AnnouncementOut)
async def create(body: AnnouncementIn, session: AsyncSession = Session):
    return await AnnouncementService(session).save(None, body.model_dump())


@router.put("/{announcement_id}", response_model=AnnouncementOut)
async def update(announcement_id: str, body: AnnouncementIn, session: AsyncSession = Session):
    return await AnnouncementService(session).save(announcement_id, body.model_dump())


@router.delete("/{announcement_id}")
async def delete(announcement_id: str, session: AsyncSession = Session):
    await AnnouncementService(session).delete(announcement_id)
    return {"ok": True}
