"""
Directory of active users, used to invite people into team chats.
"""
from fastapi import APIRouter, Depends
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, active_user
from app.models import Role, User
from app.schemas.chat import MemberOut

router = APIRouter(prefix="/api/directory", tags=["directory"])


@router.get("", response_model=list[MemberOut])
async def directory(q: str = "", user: User = Depends(active_user), session: AsyncSession = Session):
    query = select(User).where(User.role != Role.PENDING, User.id != user.id)
    if q:
        query = query.where(or_(User.name.ilike(f"%{q}%"), User.email.ilike(f"%{q}%")))
    return (await session.scalars(query.order_by(User.name).limit(50))).all()
