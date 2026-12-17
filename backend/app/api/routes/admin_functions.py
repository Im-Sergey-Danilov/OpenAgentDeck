"""
Admin: custom Python functions (agent tools) with a test runner.
"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, admin_user
from app.models import User
from app.services.functions.function_service import TEMPLATE, FunctionService
from app.services.functions.function_tool import function_runner

router = APIRouter(prefix="/api/admin/functions", tags=["admin"])


class FunctionIn(BaseModel):
    name: str
    description: str = ""
    parameters: dict = {"type": "object", "properties": {}}
    code: str
    enabled: bool = True
    requires_approval: bool = False
    network: bool = False
    min_role: str = "user"


class FunctionOut(FunctionIn):
    model_config = ConfigDict(from_attributes=True)

    id: str


class TestIn(BaseModel):
    args: dict = {}


@router.get("", response_model=list[FunctionOut])
async def list_functions(_: User = Depends(admin_user), session: AsyncSession = Session):
    return await FunctionService(session).list()


@router.get("/template")
async def template(_: User = Depends(admin_user)):
    return {"code": TEMPLATE}


@router.post("", response_model=FunctionOut)
async def create(body: FunctionIn, _: User = Depends(admin_user), session: AsyncSession = Session):
    return await FunctionService(session).save(None, body.model_dump())


@router.put("/{function_id}", response_model=FunctionOut)
async def update(function_id: str, body: FunctionIn, _: User = Depends(admin_user), session: AsyncSession = Session):
    return await FunctionService(session).save(function_id, body.model_dump())


@router.delete("/{function_id}")
async def delete(function_id: str, _: User = Depends(admin_user), session: AsyncSession = Session):
    await FunctionService(session).delete(function_id)
    return {"ok": True}


@router.post("/{function_id}/test")
async def test(function_id: str, body: TestIn, admin: User = Depends(admin_user), session: AsyncSession = Session):
    function = await FunctionService(session).get(function_id)
    return {"output": await function_runner.execute(function, body.args, admin, None)}
