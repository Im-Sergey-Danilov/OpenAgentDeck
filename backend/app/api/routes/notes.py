"""
The user's notes: list, write, edit and delete them, switch automatic learning, and remember a chat message on request.
"""
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, active_user
from app.models import Chat, Message, User
from app.services.chat_service import ChatService
from app.services.errors import BadRequest, NotFound
from app.services.notes.note_extractor import note_extractor
from app.services.notes.note_service import MAX_NOTE_CHARS, NoteService
from app.services.settings_service import settings_service

router = APIRouter(prefix="/api/me/notes", tags=["notes"])


class NoteIn(BaseModel):
    content: str = Field(min_length=1, max_length=MAX_NOTE_CHARS)


class NotePrefs(BaseModel):
    auto: bool


class FromMessage(BaseModel):
    message_id: str


class NoteOut(BaseModel):
    id: str
    content: str
    origin: str
    chat_id: str | None
    chat_title: str | None = None
    created_at: datetime
    updated_at: datetime


async def _out(session: AsyncSession, notes) -> list[NoteOut]:
    titles = {c.id: c.title for c in [await session.get(Chat, i) for i in {n.chat_id for n in notes if n.chat_id}] if c}
    return [NoteOut(id=n.id, content=n.content, origin=n.origin, chat_id=n.chat_id, chat_title=titles.get(n.chat_id),
                    created_at=n.created_at, updated_at=n.updated_at) for n in notes]


@router.get("")
async def list_notes(user: User = Depends(active_user), session: AsyncSession = Session):
    cfg = settings_service.section("notes")
    return {
        "enabled": bool(cfg["enabled"]),
        "auto_available": bool(cfg["auto_extract"]),
        "auto": bool((user.preferences or {}).get("notes_auto", True)),
        "max_notes": int(cfg["max_notes"]),
        "notes": await _out(session, await NoteService(session).list(user.id)),
    }


@router.post("", response_model=NoteOut)
async def add_note(body: NoteIn, user: User = Depends(active_user), session: AsyncSession = Session):
    note = await NoteService(session).add(user.id, body.content, "user")
    if not note:
        raise BadRequest("This is already noted")
    return (await _out(session, [note]))[0]


@router.patch("/{note_id}", response_model=NoteOut)
async def edit_note(note_id: str, body: NoteIn, user: User = Depends(active_user), session: AsyncSession = Session):
    return (await _out(session, [await NoteService(session).update(user.id, note_id, body.content)]))[0]


@router.delete("/{note_id}")
async def delete_note(note_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    await NoteService(session).remove(user.id, note_id)
    return {"ok": True}


@router.delete("")
async def clear_notes(user: User = Depends(active_user), session: AsyncSession = Session):
    await NoteService(session).clear(user.id)
    return {"ok": True}


@router.put("/preferences")
async def set_prefs(body: NotePrefs, user: User = Depends(active_user), session: AsyncSession = Session):
    user.preferences = {**(user.preferences or {}), "notes_auto": body.auto}
    await session.commit()
    return {"auto": body.auto}


@router.post("/from-message", response_model=list[NoteOut])
async def remember_message(body: FromMessage, user: User = Depends(active_user), session: AsyncSession = Session):
    if not settings_service.get("notes", "enabled"):
        raise BadRequest("Notes are disabled by your administrator")
    message = await session.get(Message, body.message_id)
    if not message:
        raise NotFound("Message not found")
    chat = await ChatService(session).get(user, message.chat_id)
    messages = await ChatService(session).messages(chat.id)
    index = next(i for i, m in enumerate(messages) if m.id == message.id)
    window = [m for m in messages[max(0, index - 6): index + 1] if m.role in ("user", "assistant") and m.content]
    exchange = "\n\n".join(f"{'User' if m.role == 'user' else 'Assistant'}: {m.content[:3000]}" for m in window[-3:])
    added = await note_extractor.extract(user.id, chat.id, message.model or chat.model, exchange, explicit=True)
    return await _out(session, added)
