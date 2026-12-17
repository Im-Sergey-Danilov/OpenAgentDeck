"""
Context compression: summarises older messages of a chat so the prompt fits the model window.
"""
from app.core.database import database
from app.models import Chat, MessageStatus
from app.services.chat_service import ChatService
from app.services.completion_helper import completion_helper
from app.services.llm.token_counter import token_counter
from app.services.settings_service import settings_service


class CompressionService:
    prompt = (
        "Summarise the conversation so far for your own future reference. Keep facts, decisions, names, numbers, "
        "open questions, files and tool results that matter. Use concise bullet points in the user's language."
    )

    def needs_compression(self, messages: list[dict]) -> bool:
        cfg = settings_service.section("compression")
        return bool(cfg["auto"]) and token_counter.count_messages(messages) > int(cfg["threshold_tokens"])

    async def compress(self, chat_id: str, user_id: str, model: str | None) -> bool:
        keep_last = int(settings_service.get("compression", "keep_last"))
        async with database.sessionmaker() as session:
            chat = await session.get(Chat, chat_id)
            history = [m for m in await ChatService(session).messages(chat_id, chat.summary_upto_seq)
                       if m.status == MessageStatus.DONE]
            if len(history) <= keep_last:
                return False
            cut = len(history) - keep_last
            while cut > 0 and history[cut].role == "tool":
                cut -= 1
            to_fold = history[:cut]
            if not to_fold:
                return False
            transcript = "\n\n".join(f"{m.role}: {m.content}" for m in to_fold if m.content)
            previous = chat.summary or ""
        messages = [
            {"role": "system", "content": self.prompt},
            {"role": "user", "content": f"Earlier summary:\n{previous}\n\nNew messages:\n{transcript[-120000:]}"},
        ]
        summary = await completion_helper.run(user_id, messages, "compression", model, chat_id, max_tokens=2048)
        async with database.sessionmaker() as session:
            chat = await session.get(Chat, chat_id)
            chat.summary = summary
            chat.summary_upto_seq = to_fold[-1].seq
            await session.commit()
        return True


compression_service = CompressionService()
