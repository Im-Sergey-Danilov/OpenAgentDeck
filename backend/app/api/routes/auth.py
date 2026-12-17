"""
Sign-up, sign-in and the current user's profile.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, current_user
from app.models import User
from app.schemas.auth import LoginIn, ProfileUpdate, RegisterIn, TokenOut, UserOut
from app.services.auth_service import AuthService
from app.services.llm.model_policy import model_policy
from app.services.user_service import UserService

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=TokenOut)
async def register(body: RegisterIn, session: AsyncSession = Session):
    service = AuthService(session)
    user = await service.register(body.email, body.name, body.password)
    return TokenOut(token=service.issue_token(user), user=UserOut.model_validate(user))


@router.post("/login", response_model=TokenOut)
async def login(body: LoginIn, session: AsyncSession = Session):
    service = AuthService(session)
    user = await service.login(body.email, body.password)
    return TokenOut(token=service.issue_token(user), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
async def me(user: User = Depends(current_user)):
    return user


@router.patch("/me", response_model=UserOut)
async def update_me(body: ProfileUpdate, user: User = Depends(current_user), session: AsyncSession = Session):
    if "default_model" in body.model_fields_set:
        allowed = {m.id for m in await model_policy.allowed(user)}
        if body.default_model and body.default_model not in allowed:
            raise HTTPException(400, "This model is not available to you")
        user.preferences = {**(user.preferences or {}), "default_model": body.default_model or None}
    if "language" in body.model_fields_set:
        if body.language not in (None, "", "en", "de"):
            raise HTTPException(400, "Unknown language")
        user.preferences = {**(user.preferences or {}), "language": body.language or None}
    return await UserService(session).update_profile(user, body.name, body.password)
