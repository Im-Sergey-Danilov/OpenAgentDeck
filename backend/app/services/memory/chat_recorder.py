"""
Keeps the assistant's own work in the memory engine: a compact, rolling digest of every chat and, for each file or
document the assistant created, a description of what it is and why it was made.
"""
import asyncio
import json
import logging
import re
from datetime import datetime

from sqlalchemy import select

from app.core.database import database
from app.models import Chat, Document, Message, StoredFile
from app.models.base import utcnow
from app.services.completion_helper import completion_helper
from app.services.memory.source import MemoryItem
from app.services.memory.store import MemoryStore
from app.services.settings_service import settings_service

log = logging.getLogger(__name__)

SOURCE_ID = "assistant"
DEFAULT_TITLES = ("New chat", "Telegram", "Creative task")
PROMPT = (
    "You keep the long-term memory of an assistant. Update the digest of one conversation and describe the files the "
    "assistant created in it.\n"
    "digest: 2-5 sentences, max 600 characters, in the user's language: what the user wanted, what was done or decided, "
    "results, and what is still open. Merge the previous digest with the latest exchange; keep names, numbers and "
    "dates that matter; drop small talk.\n"
    "files: for each listed new file, one sentence saying what it contains and for which purpose or request it was "
    "made (e.g. 'Q3 sales summary for the board meeting on 12 May, requested by the user').\n"
    'Reply with JSON only: {"digest": "...", "files": {"<file id>": "..."}}'
)


class ChatRecorder:
    max_exchange = 6000

    @staticmethod
    def enabled() -> bool:
        cfg = settings_service.section("memory")
        return bool(cfg["enabled"] and cfg.get("chat_memory", True))

    async def _created(self, chat_id: str, user_id: str, since: datetime) -> list[tuple[str, str, str]]:
        async with database.sessionmaker() as session:
            documents = (await session.scalars(select(Document).where(
                Document.chat_id == chat_id, Document.updated_at >= since))).all()
            attached = {f for a in (await session.scalars(select(Message.attachments).where(
                Message.chat_id == chat_id, Message.attachments.is_not(None)))).all() for f in a or []}
            files = (await session.scalars(select(StoredFile).where(
                StoredFile.chat_id == chat_id, StoredFile.owner_id == user_id, StoredFile.created_at >= since))).all()
        items = [(d.id, f"{d.title} ({d.kind}, .{d.format})", "document") for d in documents]
        return items + [(f.id, f.filename, "file") for f in files if f.id not in attached]

    @staticmethod
    def _parse(text: str) -> dict:
        match = re.search(r"\{.*\}", text, re.S)
        try:
            return json.loads(match.group(0)) if match else {}
        except json.JSONDecodeError:
            return {}

    async def record(self, user_id: str, chat_id: str, model: str, run_started: datetime, exchange: str) -> None:
        if not self.enabled():
            return
        created = await self._created(chat_id, user_id, run_started)
        for _ in range(10):
            async with database.sessionmaker() as session:
                chat = await session.get(Chat, chat_id)
            if not chat or chat.title not in DEFAULT_TITLES:
                break
            await asyncio.sleep(1)
        async with database.sessionmaker() as session:
            previous = await MemoryStore(session).get_external(user_id, SOURCE_ID, f"chat:{chat_id}")
        if not chat:
            return
        listing = "\n".join(f"- {i}: {title}" for i, title, _ in created) or "(none)"
        messages = [
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": f"CHAT TITLE: {chat.title}\n\nPREVIOUS DIGEST:\n{previous.body if previous else '(none)'}"
                                        f"\n\nLATEST EXCHANGE:\n{exchange[-self.max_exchange:]}\n\nNEW FILES:\n{listing}"},
        ]
        try:
            data = self._parse(await completion_helper.run(user_id, messages, "memory", model, chat_id, max_tokens=600))
        except Exception as exc:
            log.warning("chat memory failed: %s", exc)
            return
        now = utcnow()
        purposes = data.get("files") if isinstance(data.get("files"), dict) else {}
        async with database.sessionmaker() as session:
            store = MemoryStore(session)
            digest = str(data.get("digest") or "").strip()
            if digest:
                await store.upsert(user_id, SOURCE_ID, "Chats", MemoryItem(
                    kind="chat", external_id=f"chat:{chat_id}", occurred_at=now, sender="assistant",
                    subject=chat.title, body=digest[:2000], location=chat.title, meta={"chat_id": chat_id}))
            for item_id, title, kind in created:
                purpose = str(purposes.get(item_id) or "").strip() or f"Created in the chat “{chat.title}”."
                await store.upsert(user_id, SOURCE_ID, "Files", MemoryItem(
                    kind="file", external_id=f"{kind}:{item_id}", occurred_at=now, sender="assistant",
                    subject=title, body=purpose[:1000], location=chat.title,
                    meta={"chat_id": chat_id, f"{kind}_id": item_id}))

    async def recent_block(self, user_id: str, current_chat_id: str) -> str:
        limit = int(settings_service.get("memory", "recent_chats_in_prompt") or 0)
        if not self.enabled() or limit <= 0:
            return ""
        async with database.sessionmaker() as session:
            events = await MemoryStore(session).recent(user_id, "chat", limit, f"chat:{current_chat_id}")
        return "\n".join(f"- {e.occurred_at:%Y-%m-%d} “{e.subject}”: {e.body}" for e in events)


chat_recorder = ChatRecorder()
