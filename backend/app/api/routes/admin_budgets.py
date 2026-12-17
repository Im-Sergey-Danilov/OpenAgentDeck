"""
Admin: push role budgets to LiteLLM, show user spend and reset it.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, admin_user
from app.models import User
from app.services.budget_service import budget_service
from app.services.user_service import UserService

router = APIRouter(prefix="/api/admin/budgets", tags=["admin"], dependencies=[Depends(admin_user)])


def _require_enabled() -> None:
    if not budget_service.enabled():
        raise HTTPException(400, "Enable budgets and select the LiteLLM connection first")


@router.post("/sync")
async def sync():
    _require_enabled()
    try:
        return await budget_service.sync_all()
    except Exception as exc:
        raise HTTPException(502, f"LiteLLM: {exc}")


@router.get("/users/{user_id}")
async def spend(user_id: str):
    _require_enabled()
    try:
        return await budget_service.spend(user_id)
    except Exception as exc:
        raise HTTPException(502, f"LiteLLM: {exc}")


@router.post("/users/{user_id}/reset")
async def reset(user_id: str, session: AsyncSession = Session):
    _require_enabled()
    user = await UserService(session).get(user_id)
    try:
        await budget_service.reset(user)
    except Exception as exc:
        raise HTTPException(502, f"LiteLLM: {exc}")
    return {"ok": True}
