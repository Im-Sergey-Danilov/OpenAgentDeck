"""
Stores a user's notes: listing, adding without duplicates, editing, removing, the per-user limit and the prompt block.
"""
from __future__ import annotations

import re

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import UserNote
from app.services.errors import BadRequest, NotFound
from app.services.settings_service import settings_service

MAX_NOTE_CHARS = 500


def _norm(text: str) -> str:
    return re.sub(r"[\W_]+", " ", text.lower()).strip()


class NoteService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list(self, user_id: str) -> list[UserNote]:
        statement = select(UserNote).where(UserNote.user_id == user_id).order_by(UserNote.created_at.desc())
        return list((await self.session.scalars(statement)).all())

    async def get(self, user_id: str, note_id: str) -> UserNote:
        note = await self.session.get(UserNote, note_id)
        if not note or note.user_id != user_id:
            raise NotFound("Note not found")
        return note

    async def find(self, user_id: str, ref: str) -> UserNote | None:
        ref = ref.strip().strip("[]")
        if len(ref) < 4:
            return None
        statement = select(UserNote).where(UserNote.user_id == user_id, UserNote.id.startswith(ref))
        return (await self.session.scalars(statement)).first()

    async def add(self, user_id: str, content: str, origin: str = "user", chat_id: str | None = None) -> UserNote | None:
        content = " ".join(content.split())[:MAX_NOTE_CHARS]
        if not content:
            raise BadRequest("The note is empty")
        existing = await self.list(user_id)
        if any(_norm(n.content) == _norm(content) for n in existing):
            return None
        limit = int(settings_service.get("notes", "max_notes"))
        if len(existing) >= limit:
            removable = [n for n in reversed(existing) if n.origin != "user"]
            if not removable:
                raise BadRequest(f"You already have {limit} notes. Delete some first.")
            await self.session.delete(removable[0])
        note = UserNote(user_id=user_id, content=content, origin=origin, chat_id=chat_id)
        self.session.add(note)
        await self.session.commit()
        return note

    async def update(self, user_id: str, note_id: str, content: str) -> UserNote:
        note = await self.get(user_id, note_id)
        note.content = " ".join(content.split())[:MAX_NOTE_CHARS]
        note.origin = "user"
        await self.session.commit()
        return note

    async def remove(self, user_id: str, note_id: str) -> None:
        await self.session.delete(await self.get(user_id, note_id))
        await self.session.commit()

    async def clear(self, user_id: str) -> None:
        await self.session.execute(delete(UserNote).where(UserNote.user_id == user_id))
        await self.session.commit()

    async def count(self, user_id: str) -> int:
        return await self.session.scalar(select(func.count()).where(UserNote.user_id == user_id)) or 0

    @staticmethod
    def render(notes: list[UserNote]) -> str:
        budget = int(settings_service.get("notes", "prompt_chars"))
        lines: list[str] = []
        for note in notes:
            line = f"- [{note.id[:8]}] {note.content}"
            budget -= len(line)
            if budget < 0:
                break
            lines.append(line)
        return "\n".join(lines)
