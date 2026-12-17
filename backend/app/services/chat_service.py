"""
Chat and message persistence, scoped to the owner and, for team chats, to its members.
"""
from __future__ import annotations

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Chat, ChatMember, MemoryEvent, Message, MessageStatus, Role, User
from app.models.base import utcnow
from app.services.errors import BadRequest, Forbidden, NotFound


class ChatService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list(self, user_id: str, archived: bool = False, owned_only: bool = False) -> list[Chat]:
        member_of = select(ChatMember.chat_id).where(ChatMember.user_id == user_id)
        scope = Chat.owner_id == user_id if owned_only else or_(Chat.owner_id == user_id, Chat.id.in_(member_of))
        query = (
            select(Chat)
            .where(scope, Chat.archived.is_(archived))
            .order_by(Chat.pinned.desc(), Chat.updated_at.desc())
        )
        return list((await self.session.scalars(query)).all())

    async def is_member(self, user_id: str, chat: Chat) -> bool:
        if chat.owner_id == user_id:
            return True
        return bool(await self.session.get(ChatMember, (chat.id, user_id)))

    async def get(self, user: User, chat_id: str) -> Chat:
        chat = await self.session.get(Chat, chat_id)
        if not chat or not await self.is_member(user.id, chat):
            raise NotFound("Chat not found")
        return chat

    async def get_owned(self, user: User, chat_id: str) -> Chat:
        chat = await self.get(user, chat_id)
        if chat.owner_id != user.id:
            raise Forbidden("Only the chat owner can do this")
        return chat

    async def member_ids(self, chat: Chat) -> list[str]:
        rows = await self.session.scalars(select(ChatMember.user_id).where(ChatMember.chat_id == chat.id))
        return [chat.owner_id, *rows.all()]

    async def members(self, chat: Chat) -> list[User]:
        ids = await self.member_ids(chat)
        users = (await self.session.scalars(select(User).where(User.id.in_(ids)))).all()
        return sorted(users, key=lambda u: (u.id != chat.owner_id, u.name.lower()))

    async def add_members(self, chat: Chat, user_ids: list[str]) -> None:
        existing = set(await self.member_ids(chat))
        for user_id in set(user_ids) - existing:
            user = await self.session.get(User, user_id)
            if not user or not user.has_role(Role.USER):
                raise BadRequest("Unknown or inactive user")
            self.session.add(ChatMember(chat_id=chat.id, user_id=user_id))
        await self.session.commit()

    async def remove_member(self, chat: Chat, user_id: str) -> None:
        await self.session.execute(
            delete(ChatMember).where(ChatMember.chat_id == chat.id, ChatMember.user_id == user_id))
        await self.session.commit()

    async def is_team(self, chat: Chat) -> bool:
        return bool(await self.session.scalar(select(func.count()).where(ChatMember.chat_id == chat.id)))

    async def get_any(self, chat_id: str) -> Chat:
        chat = await self.session.get(Chat, chat_id)
        if not chat:
            raise NotFound("Chat not found")
        return chat

    async def create(self, owner: User, model: str | None, title: str | None = None, mode: str = "chat") -> Chat:
        chat = Chat(owner_id=owner.id, model=model, title=title or "New chat", mode=mode)
        self.session.add(chat)
        await self.session.commit()
        return chat

    async def update(self, chat: Chat, data: dict) -> Chat:
        for field in ("title", "model", "auto_approve", "pinned", "archived"):
            if data.get(field) is not None:
                setattr(chat, field, data[field])
        await self.session.commit()
        return chat

    async def delete(self, chat: Chat) -> None:
        await self.session.execute(delete(MemoryEvent).where(
            MemoryEvent.source_id == "assistant", MemoryEvent.meta["chat_id"].astext == chat.id))
        await self.session.delete(chat)
        await self.session.commit()

    async def messages(self, chat_id: str, after_seq: int = 0) -> list[Message]:
        query = select(Message).where(Message.chat_id == chat_id, Message.seq > after_seq).order_by(Message.seq)
        return list((await self.session.scalars(query)).all())

    async def add_message(self, chat: Chat, **fields) -> Message:
        last = await self.session.scalar(select(func.max(Message.seq)).where(Message.chat_id == chat.id))
        message = Message(chat_id=chat.id, seq=(last or 0) + 1, **fields)
        self.session.add(message)
        chat.updated_at = utcnow()
        await self.session.commit()
        return message

    async def truncate_after(self, chat: Chat, seq: int) -> None:
        await self.session.execute(delete(Message).where(Message.chat_id == chat.id, Message.seq > seq))
        await self.session.commit()

    async def mark_stale_runs(self) -> None:
        await self.session.execute(
            update(Message)
            .where(Message.status.in_([MessageStatus.RUNNING, MessageStatus.WAITING]))
            .values(status=MessageStatus.ERROR)
        )
        await self.session.commit()
