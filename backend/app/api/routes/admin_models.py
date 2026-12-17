"""
Admin: all models from every connection with their visibility (public / private to groups), labels and state.
"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.api.deps import admin_user
from app.services.llm.model_catalog import model_catalog
from app.services.llm.model_registry import model_registry

router = APIRouter(prefix="/api/admin/models", tags=["admin"], dependencies=[Depends(admin_user)])


class ModelConfigIn(BaseModel):
    display_name: str | None = None
    description: str | None = None
    public: bool | None = None
    group_ids: list[str] | None = None
    enabled: bool | None = None
    sort_order: int | None = None


@router.get("")
async def list_models():
    return [vars(m) for m in await model_registry.all()]


@router.post("/refresh")
async def refresh():
    await model_catalog.invalidate()
    return [vars(m) for m in await model_registry.all()]


@router.put("/{model_id:path}")
async def update_model(model_id: str, body: ModelConfigIn):
    await model_registry.save(model_id, body.model_dump(exclude_none=True))
    return {"ok": True}
