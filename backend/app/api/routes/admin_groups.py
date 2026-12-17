"""
Admin: group CRUD with memberships.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, admin_user
from app.schemas.admin import GroupIn, GroupOut
from app.services.group_service import GroupService

router = APIRouter(prefix="/api/admin/groups", tags=["admin"], dependencies=[Depends(admin_user)])


@router.get("", response_model=list[GroupOut])
async def list_groups(session: AsyncSession = Session):
    return [GroupOut(id=g.id, name=g.name, description=g.description, member_ids=m)
            for g, m in await GroupService(session).list()]


@router.post("", response_model=GroupOut)
async def create_group(body: GroupIn, session: AsyncSession = Session):
    group = await GroupService(session).save(None, body.name, body.description, body.member_ids)
    return GroupOut(id=group.id, name=group.name, description=group.description, member_ids=body.member_ids)


@router.put("/{group_id}", response_model=GroupOut)
async def update_group(group_id: str, body: GroupIn, session: AsyncSession = Session):
    group = await GroupService(session).save(group_id, body.name, body.description, body.member_ids)
    return GroupOut(id=group.id, name=group.name, description=group.description, member_ids=body.member_ids)


@router.delete("/{group_id}")
async def delete_group(group_id: str, session: AsyncSession = Session):
    await GroupService(session).delete(group_id)
    return {"ok": True}
