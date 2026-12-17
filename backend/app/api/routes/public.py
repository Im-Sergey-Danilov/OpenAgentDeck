"""
Public configuration (branding, theme, sign-up state) and active announcements.
"""
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, current_user
from app.models import User
from app.schemas.admin import AnnouncementOut
from app.services.announcement_service import AnnouncementService
from app.services.settings_service import settings_service

router = APIRouter(prefix="/api", tags=["public"])


@router.get("/config")
async def public_config(session: AsyncSession = Session):
    has_users = bool(await session.scalar(select(func.count(User.id))))
    return {**settings_service.public(), "first_run": not has_users}


@router.get("/announcements", response_model=list[AnnouncementOut])
async def announcements(_: User = Depends(current_user), session: AsyncSession = Session):
    return await AnnouncementService(session).list_active()
