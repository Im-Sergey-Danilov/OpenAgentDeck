"""
Links web accounts to Telegram accounts with one-time codes, and reads or removes those links.
"""
import secrets

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.redis import redis_client
from app.models import TelegramLink


class TelegramLinkService:
    ttl = 900

    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    async def new_code(user_id: str) -> str:
        code = secrets.token_urlsafe(12)
        await redis_client.set(f"aui:tg:code:{code}", user_id, ex=TelegramLinkService.ttl)
        return code

    async def redeem(self, code: str, telegram_user_id: int, telegram_chat_id: int, username: str) -> str | None:
        user_id = await redis_client.getdel(f"aui:tg:code:{code}")
        if not user_id:
            return None
        existing = await self.session.scalar(select(TelegramLink).where(TelegramLink.telegram_user_id == telegram_user_id))
        if existing and existing.user_id != user_id:
            await self.session.delete(existing)
            await self.session.flush()
        link = await self.session.get(TelegramLink, user_id) or TelegramLink(user_id=user_id)
        link.telegram_user_id, link.telegram_chat_id, link.username = telegram_user_id, telegram_chat_id, username
        self.session.add(link)
        await self.session.commit()
        return user_id

    async def by_telegram(self, telegram_user_id: int) -> TelegramLink | None:
        return await self.session.scalar(select(TelegramLink).where(TelegramLink.telegram_user_id == telegram_user_id))

    async def for_user(self, user_id: str) -> TelegramLink | None:
        return await self.session.get(TelegramLink, user_id)

    async def unlink(self, user_id: str) -> None:
        link = await self.for_user(user_id)
        if link:
            await self.session.delete(link)
            await self.session.commit()
