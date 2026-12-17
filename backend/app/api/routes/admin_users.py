"""
Admin: user listing, creation by the superadmin, role and password changes and deletion.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, admin_user
from app.models import User
from app.schemas.auth import UserAdminUpdate, UserCreate, UserOut
from app.services.user_service import UserService

router = APIRouter(prefix="/api/admin/users", tags=["admin"])


@router.get("", response_model=list[UserOut])
async def list_users(_: User = Depends(admin_user), session: AsyncSession = Session):
    return await UserService(session).list()


@router.post("", response_model=UserOut)
async def create_user(body: UserCreate, actor: User = Depends(admin_user), session: AsyncSession = Session):
    return await UserService(session).create(actor, body.email, body.name, body.password, body.role)


@router.patch("/{user_id}", response_model=UserOut)
async def update_user(user_id: str, body: UserAdminUpdate, actor: User = Depends(admin_user),
                      session: AsyncSession = Session):
    return await UserService(session).update(actor, user_id, body.role, body.name, body.password)


@router.delete("/{user_id}")
async def delete_user(user_id: str, actor: User = Depends(admin_user), session: AsyncSession = Session):
    await UserService(session).delete(actor, user_id)
    return {"ok": True}
