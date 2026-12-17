"""
Generates a short chat title from the first exchange.
"""
import logging

from app.core.database import database
from app.models import Chat
from app.services.completion_helper import completion_helper
from app.services.event_bus import event_bus

log = logging.getLogger(__name__)


class TitleService:
    prompt = "Write a short title (max 6 words, no quotes, same language as the user) for this conversation."

    async def generate(self, chat_id: str, user_id: str, model: str, user_text: str, answer: str) -> None:
        messages = [
            {"role": "system", "content": self.prompt},
            {"role": "user", "content": f"User: {user_text[:2000]}\n\nAssistant: {answer[:2000]}"},
        ]
        try:
            title = await completion_helper.run(user_id, messages, "title", model, chat_id, max_tokens=30)
        except Exception as exc:
            log.warning("title generation failed: %s", exc)
            return
        title = title.strip().strip('"').splitlines()[0][:120] if title else ""
        if not title:
            return
        async with database.sessionmaker() as session:
            chat = await session.get(Chat, chat_id)
            if chat:
                chat.title = title
                await session.commit()
        await event_bus.to_user(user_id, {"type": "chat_updated", "chat_id": chat_id, "title": title})


title_service = TitleService()
