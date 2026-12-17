"""
Per-user connector credentials: encrypted at rest with the user's key, never returned to clients.
"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.vault import vault
from app.models import ConnectorInstance, User, UserCredential
from app.services.connectors.base import Connector
from app.services.connectors.registry import connector_registry
from app.services.errors import BadRequest


class CredentialService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def _row(self, user_id: str, instance_id: str) -> UserCredential | None:
        query = select(UserCredential).where(UserCredential.user_id == user_id, UserCredential.instance_id == instance_id)
        return await self.session.scalar(query)

    async def configured_ids(self, user_id: str) -> set[str]:
        rows = await self.session.scalars(select(UserCredential.instance_id).where(UserCredential.user_id == user_id))
        return set(rows.all())

    async def save(self, user: User, instance: ConnectorInstance, values: dict) -> None:
        connector_cls = connector_registry.get(instance.kind)
        if instance.credential_mode != "user":
            raise BadRequest("This integration uses credentials managed by the administrator")
        row = await self._row(user.id, instance.id)
        current = vault.decrypt(vault.user_scope(user.id), row.secret) if row else {}
        cleaned = {k: v.strip() if isinstance(v, str) else v for k, v in values.items()}
        merged = {**current, **{k: v for k, v in cleaned.items() if v not in (None, "")}}
        missing = [f.label for f in connector_cls.fields_for(instance.options) if f.required and not merged.get(f.key)]
        if missing:
            raise BadRequest(f"Missing: {', '.join(missing)}")
        if row is None:
            row = UserCredential(user_id=user.id, instance_id=instance.id, secret="")
            self.session.add(row)
        row.secret = vault.encrypt(vault.user_scope(user.id), merged)
        await self.session.commit()

    async def clear(self, user: User, instance_id: str) -> None:
        row = await self._row(user.id, instance_id)
        if row:
            await self.session.delete(row)
            await self.session.commit()

    @staticmethod
    def shared_scope(instance_id: str) -> str:
        return f"connector:{instance_id}"

    async def build_connector(self, user_id: str, instance: ConnectorInstance) -> Connector | None:
        connector_cls = connector_registry.get(instance.kind)
        if not connector_cls:
            return None
        if instance.credential_mode == "shared":
            if not instance.shared_secret and connector_cls.fields_for(instance.options):
                return None
            credentials = vault.decrypt(self.shared_scope(instance.id), instance.shared_secret)
            credentials = {k: v.strip() if isinstance(v, str) else v for k, v in credentials.items()}
        elif not connector_cls.fields_for(instance.options):
            credentials = {}
        else:
            row = await self._row(user_id, instance.id)
            if not row:
                return None
            credentials = vault.decrypt(vault.user_scope(user_id), row.secret)
            credentials = {k: v.strip() if isinstance(v, str) else v for k, v in credentials.items()}
        return connector_cls(instance.name, instance.base_url, instance.options, credentials)

    def is_ready(self, instance: ConnectorInstance, configured_ids: set[str]) -> bool:
        connector_cls = connector_registry.get(instance.kind)
        fields = connector_cls.fields_for(instance.options) if connector_cls else []
        if instance.credential_mode == "shared":
            return bool(instance.shared_secret) or not fields
        return not fields or instance.id in configured_ids
