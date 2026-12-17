"""
Validates and starts an agent run for a chat: stores the user message with attachments, creates the
assistant placeholder and hands it to the run manager. Shared by the web API, Telegram and creative mode.
"""
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Chat, Message, MessageStatus, User
from app.services.agent.run_manager import run_manager
from app.services.chat_service import ChatService
from app.services.errors import BadRequest, Conflict
from app.services.event_bus import event_bus
from app.services.file_service import FileService
from app.services.llm.model_policy import model_policy
from app.services.run_stream import run_stream


@dataclass
class StartedRun:
    run_id: str
    user_message: Message | None
    assistant_message: Message


class RunStarter:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.chats = ChatService(session)

    async def start(self, user: User, chat: Chat, content: str, model: str | None = None,
                    attachments: list[str] | None = None, regenerate: bool = False, phase: str | None = None,
                    origin: str = "web") -> StartedRun:
        history = await self.chats.messages(chat.id)
        if any(m.status in (MessageStatus.RUNNING, MessageStatus.WAITING) for m in history):
            raise Conflict("A run is already in progress in this chat")
        model = await model_policy.resolve(user, model, chat.model)
        if not model:
            raise BadRequest("No model is available to you. Ask an admin to add a connection or allow a model.")
        if chat.model != model:
            await self.chats.update(chat, {"model": model})
        user_message = None
        if regenerate:
            last_user = next((m for m in reversed(history) if m.role == "user"), None)
            if not last_user:
                raise BadRequest("Nothing to regenerate")
            await self.chats.truncate_after(chat, last_user.seq)
        elif phase != "execution":
            if not content.strip() and not attachments:
                raise BadRequest("Message is empty")
            files = await FileService(self.session).get_many(user, attachments or [])
            await FileService(self.session).attach(files, chat.id)
            user_message = await self.chats.add_message(chat, role="user", content=content, author_id=user.id,
                                                        attachments=[f.id for f in files] or None)
        run_id = run_manager.new_run_id()
        assistant = await self.chats.add_message(chat, role="assistant", content="", model=model,
                                                 status=MessageStatus.RUNNING, run_id=run_id)
        await run_stream.append(run_id, {"type": "queued", "origin": origin})
        run_manager.start(run_id, chat.id, user.id, assistant.id, model, phase or self._phase(chat))
        for member_id in await self.chats.member_ids(chat):
            if member_id != user.id:
                await event_bus.to_user(member_id, {"type": "chat_activity", "chat_id": chat.id, "run_id": run_id})
        return StartedRun(run_id, user_message, assistant)

    @staticmethod
    def _phase(chat: Chat) -> str:
        return "interview" if chat.mode == "creative" else "chat"
