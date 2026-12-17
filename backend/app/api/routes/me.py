"""
The user's own area: API keys, integration credentials and token usage.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, active_user
from app.models import User
from app.schemas.user_area import ApiKeyCreated, ApiKeyIn, ApiKeyOut, CredentialIn, IntegrationOut
from app.services.api_key_service import ApiKeyService
from app.services.connector_service import ConnectorService
from app.services.connectors.registry import connector_registry
from app.services.credential_service import CredentialService
from app.services.usage_service import UsageService

router = APIRouter(prefix="/api/me", tags=["me"])


@router.get("/api-keys", response_model=list[ApiKeyOut])
async def list_keys(user: User = Depends(active_user), session: AsyncSession = Session):
    return await ApiKeyService(session).list(user)


@router.post("/api-keys", response_model=ApiKeyCreated)
async def create_key(body: ApiKeyIn, user: User = Depends(active_user), session: AsyncSession = Session):
    key, raw = await ApiKeyService(session).create(user, body.name)
    return ApiKeyCreated(**ApiKeyOut.model_validate(key).model_dump(), key=raw)


@router.delete("/api-keys/{key_id}")
async def revoke_key(key_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    await ApiKeyService(session).revoke(user, key_id)
    return {"ok": True}


@router.get("/integrations", response_model=list[IntegrationOut])
async def integrations(user: User = Depends(active_user), session: AsyncSession = Session):
    credentials = CredentialService(session)
    configured = await credentials.configured_ids(user.id)
    result = []
    for instance in await ConnectorService(session).available_for(user):
        connector_cls = connector_registry.get(instance.kind)
        fields = connector_cls.fields_for(instance.options)
        managed = instance.credential_mode == "shared" or not fields
        result.append(IntegrationOut(
            id=instance.id, name=instance.name, kind=instance.kind, title=connector_cls.title,
            description=instance.description or connector_cls.description, base_url=instance.base_url,
            credential_fields=[] if managed else [f.to_dict() for f in fields],
            configured=credentials.is_ready(instance, configured), managed=managed,
            credential_help=str((instance.options or {}).get("credential_help") or ""),
        ))
    return result


@router.put("/integrations/{instance_id}")
async def save_credentials(instance_id: str, body: CredentialIn, user: User = Depends(active_user),
                           session: AsyncSession = Session):
    instance = await ConnectorService(session).available_instance(user, instance_id)
    await CredentialService(session).save(user, instance, body.values)
    return {"ok": True}


@router.post("/integrations/{instance_id}/verify")
async def verify_credentials(instance_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    instance = await ConnectorService(session).available_instance(user, instance_id)
    connector = await CredentialService(session).build_connector(user.id, instance)
    if not connector:
        return {"ok": False, "detail": "Not configured"}
    try:
        return {"ok": True, "detail": f"Connected as {await connector.verify()}"}
    except Exception as exc:
        return {"ok": False, "detail": str(exc)[:300]}


@router.delete("/integrations/{instance_id}")
async def clear_credentials(instance_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    await CredentialService(session).clear(user, instance_id)
    return {"ok": True}


@router.get("/usage")
async def usage(days: int = 30, user: User = Depends(active_user), session: AsyncSession = Session):
    return await UsageService(session).for_user(user.id, days)
