"""
Picks lasting facts about the user out of a chat exchange with a small model call and stores them as notes.
"""
import json
import logging
import re

from app.core.database import database
from app.models import User, UserNote
from app.services.completion_helper import completion_helper
from app.services.event_bus import event_bus
from app.services.notes.note_service import NoteService
from app.services.settings_service import settings_service

log = logging.getLogger(__name__)

EXPLICIT = ("The user pressed 'Remember this' on the text below, so store its key points as 1-3 notes even if they "
            "look minor. Only skip what is already noted.")


class NoteExtractor:
    max_input = 6000

    @staticmethod
    def wanted(user: User) -> bool:
        cfg = settings_service.section("notes")
        return bool(cfg["enabled"] and cfg["auto_extract"] and (user.preferences or {}).get("notes_auto", True))

    @staticmethod
    def _parse(text: str) -> tuple[list[str], list[str]]:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            return [], []
        try:
            data = json.loads(match.group(0))
        except json.JSONDecodeError:
            return [], []
        add = [str(a).strip() for a in data.get("add") or [] if str(a).strip()]
        remove = [str(r) for r in data.get("remove") or []]
        return add[:5], remove[:5]

    async def extract(self, user_id: str, chat_id: str | None, model: str | None, exchange: str,
                      explicit: bool = False) -> list[UserNote]:
        async with database.sessionmaker() as session:
            existing = NoteService.render(await NoteService(session).list(user_id)) or "(none)"
        prompt = settings_service.get("notes", "extraction_prompt") + (f"\n\n{EXPLICIT}" if explicit else "")
        messages = [
            {"role": "system", "content": prompt},
            {"role": "user", "content": f"EXISTING NOTES:\n{existing}\n\nLATEST EXCHANGE:\n{exchange[-self.max_input:]}"},
        ]
        try:
            reply = await completion_helper.run(user_id, messages, "notes", model, chat_id, max_tokens=400)
        except Exception as exc:
            log.warning("note extraction failed: %s", exc)
            return []
        add, remove = self._parse(reply)
        added: list[UserNote] = []
        async with database.sessionmaker() as session:
            service = NoteService(session)
            for ref in remove:
                note = await service.find(user_id, ref)
                if note and note.origin != "user":
                    await service.remove(user_id, note.id)
            for content in add:
                note = await service.add(user_id, content, "auto", chat_id)
                if note:
                    added.append(note)
        if added:
            await event_bus.to_user(user_id, {"type": "notes_added", "chat_id": chat_id,
                                              "notes": [n.content for n in added], "explicit": explicit})
        return added

    async def after_run(self, user: User, chat_id: str, model: str, user_text: str, answer: str) -> None:
        if not user_text.strip() or not self.wanted(user):
            return
        await self.extract(user.id, chat_id, model, f"User: {user_text[:3000]}\n\nAssistant: {answer[:2000]}")


note_extractor = NoteExtractor()
