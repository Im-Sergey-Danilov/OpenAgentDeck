"""
Local sign-up and sign-in; the first account becomes the superadmin.
"""
import asyncio

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import password_hasher, token_service
from app.models import Role, User
from app.services.budget_service import budget_service
from app.services.errors import Conflict, Forbidden, Unauthorized
from app.services.settings_service import settings_service


class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def _is_first_user(self) -> bool:
        return (await self.session.scalar(select(func.count(User.id)))) == 0

    async def register(self, email: str, name: str, password: str) -> User:
        email = email.lower().strip()
        first = await self._is_first_user()
        if not first and (not settings_service.get("general", "signup_enabled") or not self.password_login_allowed()):
            raise Forbidden("Sign-up is disabled")
        if await self.session.scalar(select(User).where(User.email == email)):
            raise Conflict("Email already registered")
        user = User(
            email=email,
            name=name.strip() or email,
            password_hash=password_hasher.hash(password),
            role=Role.ADMIN if first else self._default_role(),
            is_superadmin=first,
        )
        self.session.add(user)
        await self.session.commit()
        asyncio.create_task(budget_service.assign_safe(user))
        return user

    @staticmethod
    def _default_role() -> Role:
        try:
            role = Role(settings_service.get("general", "default_role"))
        except ValueError:
            return Role.PENDING
        return Role.PENDING if role == Role.ADMIN else role

    async def login(self, email: str, password: str) -> User:
        user = await self.session.scalar(select(User).where(User.email == email.lower().strip()))
        if not user or not user.password_hash or not password_hasher.verify(user.password_hash, password):
            raise Unauthorized("Invalid email or password")
        if not self.password_login_allowed() and not user.is_superadmin:
            raise Forbidden("Password login is disabled; use single sign-on")
        return user

    @staticmethod
    def password_login_allowed() -> bool:
        oidc = settings_service.section("oidc")
        return bool(oidc["password_login"]) or not oidc["enabled"]

    @staticmethod
    def issue_token(user: User) -> str:
        return token_service.issue(user.id)
