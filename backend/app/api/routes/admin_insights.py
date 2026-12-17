"""
Admin: token usage overview and read-only access to users' chats.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, admin_user
from app.schemas.chat import ChatOut, MessageOut
from app.services.chat_service import ChatService
from app.services.settings_service import settings_service
from app.services.usage_service import UsageService

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(admin_user)])


def _chat_access() -> None:
    if not settings_service.get("admin", "chat_access"):
        raise HTTPException(403, "Admin chat access is disabled")


@router.get("/usage")
async def usage(days: int = 30, session: AsyncSession = Session):
    return await UsageService(session).all_users(days)


@router.get("/users/{user_id}/chats", response_model=list[ChatOut], dependencies=[Depends(_chat_access)])
async def user_chats(user_id: str, session: AsyncSession = Session):
    service = ChatService(session)
    return [ChatOut.of(c) for c in await service.list(user_id) + await service.list(user_id, archived=True)]


@router.get("/chats/{chat_id}/messages", response_model=list[MessageOut], dependencies=[Depends(_chat_access)])
async def chat_messages(chat_id: str, session: AsyncSession = Session):
    await ChatService(session).get_any(chat_id)
    return await ChatService(session).messages(chat_id)
