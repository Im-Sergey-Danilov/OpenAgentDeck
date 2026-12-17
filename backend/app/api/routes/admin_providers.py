"""
Admin: LLM provider connections (LiteLLM, vLLM, any OpenAI-compatible API).
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, admin_user
from app.schemas.admin import ProviderIn, ProviderOut
from app.services.provider_service import ProviderService

router = APIRouter(prefix="/api/admin/providers", tags=["admin"], dependencies=[Depends(admin_user)])


@router.get("", response_model=list[ProviderOut])
async def list_providers(session: AsyncSession = Session):
    return [ProviderOut.of(p) for p in await ProviderService(session).list()]


@router.post("", response_model=ProviderOut)
async def create_provider(body: ProviderIn, session: AsyncSession = Session):
    return ProviderOut.of(await ProviderService(session).save(None, body.model_dump()))


@router.put("/{provider_id}", response_model=ProviderOut)
async def update_provider(provider_id: str, body: ProviderIn, session: AsyncSession = Session):
    return ProviderOut.of(await ProviderService(session).save(provider_id, body.model_dump()))


@router.delete("/{provider_id}")
async def delete_provider(provider_id: str, session: AsyncSession = Session):
    await ProviderService(session).delete(provider_id)
    return {"ok": True}


@router.post("/{provider_id}/test")
async def test_provider(provider_id: str, session: AsyncSession = Session):
    try:
        return {"ok": True, "models": await ProviderService(session).test(provider_id)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:300]}
