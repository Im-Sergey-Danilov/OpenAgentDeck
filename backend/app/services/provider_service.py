"""
Admin management of LLM provider connections, with encrypted API keys and connectivity tests.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.vault import vault
from app.models import Provider
from app.services.config_bus import config_bus
from app.services.errors import NotFound
from app.services.llm.client import OpenAICompatibleClient
from app.services.llm.model_catalog import ModelCatalog


class ProviderService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list(self) -> list[Provider]:
        return list((await self.session.scalars(select(Provider).order_by(Provider.created_at))).all())

    async def get(self, provider_id: str) -> Provider:
        provider = await self.session.get(Provider, provider_id)
        if not provider:
            raise NotFound("Provider not found")
        return provider

    async def save(self, provider_id: str | None, data: dict) -> Provider:
        provider = await self.get(provider_id) if provider_id else Provider()
        api_key = data.pop("api_key", None)
        for field in ("name", "kind", "base_url", "enabled", "model_allowlist"):
            if field in data and data[field] is not None:
                setattr(provider, field, data[field])
        if api_key is not None:
            provider.api_key_secret = vault.encrypt(vault.system_scope, {"api_key": api_key}) if api_key else None
        self.session.add(provider)
        await self.session.commit()
        await config_bus.notify(ModelCatalog.topic)
        return provider

    async def delete(self, provider_id: str) -> None:
        await self.session.delete(await self.get(provider_id))
        await self.session.commit()
        await config_bus.notify(ModelCatalog.topic)

    async def test(self, provider_id: str) -> list[str]:
        provider = await self.get(provider_id)
        api_key = vault.decrypt(vault.system_scope, provider.api_key_secret).get("api_key")
        models = await OpenAICompatibleClient(provider.base_url, api_key).list_models()
        return [m.get("id") for m in models]
