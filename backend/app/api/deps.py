"""
Request dependencies: authentication (JWT or API key) and role guards.
"""
from datetime import timedelta

from fastapi import Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_session
from app.core.security import api_key_codec, token_service
from app.models import Role, User
from app.models.base import utcnow
from app.services.api_key_service import ApiKeyService

Session = Depends(get_session)


async def current_user(authorization: str = Header(default=""), session: AsyncSession = Session) -> User:
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(401, "Not authenticated")
    if token.startswith(api_key_codec.prefix):
        user = await ApiKeyService(session).authenticate(token)
    else:
        user_id = token_service.decode(token)
        user = await session.get(User, user_id) if user_id else None
    if not user:
        raise HTTPException(401, "Invalid credentials")
    if not user.last_seen_at or utcnow() - user.last_seen_at > timedelta(minutes=5):
        user.last_seen_at = utcnow()
        await session.commit()
    return user


def require_role(minimum: Role):
    async def guard(user: User = Depends(current_user)) -> User:
        if not user.has_role(minimum):
            raise HTTPException(403, "Insufficient role" if minimum != Role.USER else "Account awaiting approval")
        return user
    return guard


active_user = require_role(Role.USER)
admin_user = require_role(Role.ADMIN)
