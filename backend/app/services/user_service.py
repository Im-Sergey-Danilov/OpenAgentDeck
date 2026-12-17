"""
User administration: listing, creation, role and password changes and deletion with superadmin safeguards.
"""
from __future__ import annotations

import asyncio

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import password_hasher
from app.models import Role, User
from app.services.budget_service import budget_service
from app.services.errors import BadRequest, Conflict, Forbidden, NotFound


class UserService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list(self) -> list[User]:
        return list((await self.session.scalars(select(User).order_by(User.created_at))).all())

    async def get(self, user_id: str) -> User:
        user = await self.session.get(User, user_id)
        if not user:
            raise NotFound("User not found")
        return user

    async def create(self, actor: User, email: str, name: str, password: str, role: str) -> User:
        if not actor.is_superadmin:
            raise Forbidden("Only the superadmin can create users")
        email = email.lower().strip()
        if await self.session.scalar(select(User).where(User.email == email)):
            raise Conflict("A user with this email already exists")
        try:
            new_role = Role(role)
        except ValueError:
            raise BadRequest(f"Unknown role {role}")
        user = User(email=email, name=name.strip() or email, password_hash=password_hasher.hash(password), role=new_role)
        self.session.add(user)
        await self.session.commit()
        asyncio.create_task(budget_service.assign_safe(user))
        return user

    async def update(self, actor: User, user_id: str, role: str | None, name: str | None,
                     password: str | None = None) -> User:
        user = await self.get(user_id)
        if password:
            if not actor.is_superadmin:
                raise Forbidden("Only the superadmin can set passwords")
            user.password_hash = password_hasher.hash(password)
        if user.is_superadmin and actor.id != user.id:
            raise Forbidden("The superadmin can only be changed by themselves")
        if role is not None:
            new_role = Role(role)
            if user.is_superadmin:
                raise BadRequest("The superadmin role cannot be changed")
            if (new_role == Role.ADMIN or user.role == Role.ADMIN) and not actor.is_superadmin:
                raise Forbidden("Only the superadmin can grant or revoke admin")
            user.role = new_role
        if name is not None:
            user.name = name
        await self.session.commit()
        if role is not None:
            asyncio.create_task(budget_service.assign_safe(user))
        return user

    async def update_profile(self, user: User, name: str | None, password: str | None) -> User:
        if name:
            user.name = name
        if password:
            user.password_hash = password_hasher.hash(password)
        await self.session.commit()
        return user

    async def delete(self, actor: User, user_id: str) -> None:
        user = await self.get(user_id)
        if user.is_superadmin:
            raise Forbidden("The superadmin cannot be deleted")
        if user.role == Role.ADMIN and not actor.is_superadmin:
            raise Forbidden("Only the superadmin can delete admins")
        await self.session.delete(user)
        await self.session.commit()
