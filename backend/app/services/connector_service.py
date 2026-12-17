"""
Admin management of connector instances and resolution of which instances a user may use.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.vault import vault
from app.models import ConnectorInstance, User
from app.services.connectors.registry import connector_registry
from app.services.errors import BadRequest, NotFound
from app.services.group_service import GroupService


class ConnectorService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list(self) -> list[ConnectorInstance]:
        return list((await self.session.scalars(select(ConnectorInstance).order_by(ConnectorInstance.name))).all())

    async def get(self, instance_id: str) -> ConnectorInstance:
        instance = await self.session.get(ConnectorInstance, instance_id)
        if not instance:
            raise NotFound("Connector not found")
        return instance

    async def save(self, instance_id: str | None, data: dict) -> ConnectorInstance:
        instance = await self.get(instance_id) if instance_id else ConnectorInstance()
        kind = data.get("kind") or instance.kind
        if not connector_registry.get(kind):
            raise BadRequest(f"Unknown connector kind '{kind}'")
        instance.kind = kind
        for field in ("name", "base_url", "options", "enabled", "for_everyone", "group_ids", "description",
                      "credential_mode"):
            if data.get(field) is not None:
                setattr(instance, field, data[field])
        if instance.credential_mode not in ("user", "shared"):
            raise BadRequest("credential_mode must be user or shared")
        self.session.add(instance)
        await self.session.flush()
        shared = data.get("shared_credentials")
        if shared:
            scope = f"connector:{instance.id}"
            current = vault.decrypt(scope, instance.shared_secret)
            merged = {**current, **{k: v.strip() if isinstance(v, str) else v for k, v in shared.items() if v not in (None, "")}}
            instance.shared_secret = vault.encrypt(scope, merged)
        if data.get("clear_shared_credentials"):
            instance.shared_secret = None
        await self.session.commit()
        return instance

    async def delete(self, instance_id: str) -> None:
        await self.session.delete(await self.get(instance_id))
        await self.session.commit()

    async def available_for(self, user: User) -> list[ConnectorInstance]:
        groups = await GroupService(self.session).group_ids_of(user.id)
        return [
            i for i in await self.list()
            if i.enabled and connector_registry.get(i.kind) and (i.for_everyone or groups & set(i.group_ids or []))
        ]

    async def available_instance(self, user: User, instance_id: str) -> ConnectorInstance:
        for instance in await self.available_for(user):
            if instance.id == instance_id:
                return instance
        raise NotFound("Connector not available")
