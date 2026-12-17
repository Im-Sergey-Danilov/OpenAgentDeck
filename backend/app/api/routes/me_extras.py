"""
The user's Telegram link, memory engine data and creative tasks.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, active_user
from app.models import MemoryCursor, Role, User
from app.schemas.chat import TaskOut
from app.services.creative.task_service import CreativeTaskService
from app.services.memory.ingestor import memory_ingestor
from app.services.memory.store import MemoryStore
from app.services.settings_service import settings_service
from app.services.telegram.bot import telegram_bot
from app.services.telegram.link_service import TelegramLinkService

router = APIRouter(prefix="/api/me", tags=["me"])


class TelegramPrefs(BaseModel):
    notify: bool


@router.get("/telegram")
async def telegram_status(user: User = Depends(active_user), session: AsyncSession = Session):
    cfg = settings_service.section("telegram")
    link = await TelegramLinkService(session).for_user(user.id)
    return {
        "available": bool(cfg["enabled"] and cfg["bot_token"]),
        "bot_username": telegram_bot.username,
        "linked": bool(link),
        "username": link.username if link else None,
        "notify": link.notify if link else True,
        "error": telegram_bot.last_error if user.has_role(Role.ADMIN) else ("" if telegram_bot.username else "unavailable"),
    }


@router.post("/telegram/link")
async def telegram_link(user: User = Depends(active_user)):
    if not telegram_bot.username:
        detail = telegram_bot.last_error or "The Telegram bot is not enabled yet"
        raise HTTPException(400, detail if user.has_role(Role.ADMIN) else "The Telegram bot is not working right now; please tell your administrator.")
    code = await TelegramLinkService.new_code(user.id)
    return {"code": code, "url": f"https://t.me/{telegram_bot.username}?start={code}"}


@router.patch("/telegram")
async def telegram_prefs(body: TelegramPrefs, user: User = Depends(active_user), session: AsyncSession = Session):
    link = await TelegramLinkService(session).for_user(user.id)
    if not link:
        raise HTTPException(404, "Telegram is not linked")
    link.notify = body.notify
    await session.commit()
    return {"ok": True}


@router.delete("/telegram")
async def telegram_unlink(user: User = Depends(active_user), session: AsyncSession = Session):
    await TelegramLinkService(session).unlink(user.id)
    return {"ok": True}


@router.get("/memory")
async def memory(q: str = "", user: User = Depends(active_user), session: AsyncSession = Session):
    store = MemoryStore(session)
    events = await store.search(user.id, q or None, limit=50)
    cursors = (await session.execute(
        MemoryCursor.__table__.select().where(MemoryCursor.user_id == user.id))).mappings().all()
    return {
        "enabled": bool(settings_service.get("memory", "enabled")),
        "stats": await store.stats(user.id),
        "errors": {c["source_id"]: c["last_error"] for c in cursors if c["last_error"]},
        "events": [{"id": e.id, "kind": e.kind, "source": e.source_name, "occurred_at": e.occurred_at,
                    "sender": e.sender, "subject": e.subject, "location": e.location, "body": e.body[:300]}
                   for e in events],
    }


@router.post("/memory/sync")
async def memory_sync(user: User = Depends(active_user)):
    return {"added": await memory_ingestor.sync_user(user.id)}


@router.delete("/memory")
async def memory_clear(user: User = Depends(active_user), session: AsyncSession = Session):
    await MemoryStore(session).clear(user.id)
    return {"ok": True}


@router.get("/tasks", response_model=list[TaskOut])
async def tasks(user: User = Depends(active_user), session: AsyncSession = Session):
    return await CreativeTaskService(session).list_for_user(user.id)
