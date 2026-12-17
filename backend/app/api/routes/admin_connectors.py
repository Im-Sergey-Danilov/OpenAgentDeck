"""
Admin: available connector kinds, connector instances with group scoping and shared credentials,
OpenAPI import for custom APIs, and connection tests.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, admin_user
from app.models import User
from app.schemas.admin import AiSetupIn, ConnectorIn, ConnectorOut, OpenApiIn, ValidateIn
from app.services.connector_service import ConnectorService
from app.services.connectors.ai_setup import api_setup_assistant
from app.services.connectors.openapi_importer import openapi_importer
from app.services.connectors.registry import connector_registry
from app.services.connectors.validator import integration_validator
from app.services.credential_service import CredentialService
from app.core.vault import vault
from app.models import UserCredential
from sqlalchemy import select

router = APIRouter(prefix="/api/admin/connectors", tags=["admin"])


@router.get("/kinds")
async def kinds(_: User = Depends(admin_user)):
    return connector_registry.describe_all()


@router.get("", response_model=list[ConnectorOut])
async def list_connectors(_: User = Depends(admin_user), session: AsyncSession = Session):
    return [ConnectorOut.of(i) for i in await ConnectorService(session).list()]


@router.post("", response_model=ConnectorOut)
async def create_connector(body: ConnectorIn, _: User = Depends(admin_user), session: AsyncSession = Session):
    return ConnectorOut.of(await ConnectorService(session).save(None, body.model_dump()))


@router.put("/{instance_id}", response_model=ConnectorOut)
async def update_connector(instance_id: str, body: ConnectorIn, _: User = Depends(admin_user),
                           session: AsyncSession = Session):
    return ConnectorOut.of(await ConnectorService(session).save(instance_id, body.model_dump()))


@router.delete("/{instance_id}")
async def delete_connector(instance_id: str, _: User = Depends(admin_user), session: AsyncSession = Session):
    await ConnectorService(session).delete(instance_id)
    return {"ok": True}


@router.post("/openapi")
async def import_openapi(body: OpenApiIn, _: User = Depends(admin_user)):
    spec = await openapi_importer.load(body.url, body.text)
    return openapi_importer.convert(spec)


@router.post("/ai-setup")
async def ai_setup(body: AiSetupIn, admin: User = Depends(admin_user), session: AsyncSession = Session):
    others = await ConnectorService(session).list()
    return await api_setup_assistant.run(admin, body.model, body.url, body.text, body.base_url, body.notes,
                                         body.test_key, others)


@router.post("/validate")
async def validate(body: ValidateIn, admin: User = Depends(admin_user), session: AsyncSession = Session):
    service = ConnectorService(session)
    instance = await service.get(body.instance_id) if body.instance_id else None
    stored = None
    if instance:
        row = await session.scalar(select(UserCredential).where(UserCredential.user_id == admin.id,
                                                                UserCredential.instance_id == instance.id))
        stored = vault.decrypt(vault.user_scope(admin.id), row.secret) if row else None
    return await integration_validator.validate(admin, body.model_dump(), await service.list(), instance, stored)


@router.post("/{instance_id}/test")
async def test_connector(instance_id: str, admin: User = Depends(admin_user), session: AsyncSession = Session):
    instance = await ConnectorService(session).get(instance_id)
    connector = await CredentialService(session).build_connector(admin.id, instance)
    if not connector:
        return {"ok": False, "detail": "No credentials: set shared credentials, or add your own under Settings → Integrations"}
    try:
        identity = await connector.verify()
        await connector.prepare()
        return {"ok": True, "detail": f"Connected ({identity}); {len(connector.tools())} tools"}
    except Exception as exc:
        return {"ok": False, "detail": str(exc)[:300]}
