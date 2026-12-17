"""
Creation, listing, revocation and verification of personal API keys.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import api_key_codec
from app.models import ApiKey, User
from app.models.base import utcnow
from app.services.errors import NotFound


class ApiKeyService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, user: User, name: str) -> tuple[ApiKey, str]:
        raw = api_key_codec.generate()
        key = ApiKey(user_id=user.id, name=name, key_hash=api_key_codec.digest(raw), hint=raw[-4:])
        self.session.add(key)
        await self.session.commit()
        return key, raw

    async def list(self, user: User) -> list[ApiKey]:
        query = select(ApiKey).where(ApiKey.user_id == user.id).order_by(ApiKey.created_at.desc())
        return list((await self.session.scalars(query)).all())

    async def revoke(self, user: User, key_id: str) -> None:
        key = await self.session.get(ApiKey, key_id)
        if not key or key.user_id != user.id:
            raise NotFound("API key not found")
        await self.session.delete(key)
        await self.session.commit()

    async def authenticate(self, raw: str) -> User | None:
        key = await self.session.scalar(select(ApiKey).where(ApiKey.key_hash == api_key_codec.digest(raw)))
        if not key:
            return None
        key.last_used_at = utcnow()
        await self.session.commit()
        return await self.session.get(User, key.user_id)
