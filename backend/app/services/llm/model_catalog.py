"""
Aggregates models from every enabled provider and resolves a model id to the client serving it.
"""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass

from sqlalchemy import select

from app.core.database import database
from app.core.vault import vault
from app.models import Provider
from app.services.config_bus import config_bus
from app.services.llm.client import OpenAICompatibleClient

log = logging.getLogger(__name__)


@dataclass
class ModelEntry:
    id: str
    provider_id: str
    provider_name: str
    owned_by: str


class ModelCatalog:
    topic = "providers"
    ttl_seconds = 120
    retry_seconds = 5

    def __init__(self) -> None:
        self._models: dict[str, ModelEntry] = {}
        self._clients: dict[str, OpenAICompatibleClient] = {}
        self._loaded_at = 0.0
        self._fresh_for = 0.0
        self._generation = 0
        self._lock = asyncio.Lock()

    async def invalidate(self) -> None:
        self._generation += 1
        self._loaded_at = 0.0

    async def _refresh(self) -> None:
        generation, failed = self._generation, False
        async with database.sessionmaker() as session:
            providers = (await session.scalars(select(Provider).where(Provider.enabled.is_(True)))).all()
        models: dict[str, ModelEntry] = {}
        clients: dict[str, OpenAICompatibleClient] = {}
        for provider in providers:
            api_key = vault.decrypt(vault.system_scope, provider.api_key_secret).get("api_key")
            client = OpenAICompatibleClient(provider.base_url, api_key)
            clients[provider.id] = client
            try:
                listed = await client.list_models()
            except Exception as exc:
                log.warning("provider %s unreachable: %s", provider.name, exc)
                failed = True
                listed = [{"id": m} for m in provider.model_allowlist or []]
            for item in listed:
                model_id = item.get("id")
                if not model_id or model_id in models:
                    continue
                if provider.model_allowlist and model_id not in provider.model_allowlist:
                    continue
                models[model_id] = ModelEntry(model_id, provider.id, provider.name, item.get("owned_by", provider.kind))
        self._models, self._clients = models, clients
        if generation == self._generation:
            self._loaded_at = time.monotonic()
            self._fresh_for = self.retry_seconds if failed else self.ttl_seconds

    async def _ensure(self) -> None:
        if time.monotonic() - self._loaded_at < self._fresh_for:
            return
        async with self._lock:
            if time.monotonic() - self._loaded_at >= self._fresh_for:
                await self._refresh()

    async def list(self) -> list[ModelEntry]:
        await self._ensure()
        return list(self._models.values())

    async def client_for(self, model_id: str) -> OpenAICompatibleClient | None:
        await self._ensure()
        entry = self._models.get(model_id)
        return self._clients.get(entry.provider_id) if entry else None

    async def default_model(self, preferred: str | None) -> str | None:
        models = await self.list()
        ids = [m.id for m in models]
        if preferred and preferred in ids:
            return preferred
        return ids[0] if ids else None


model_catalog = ModelCatalog()
config_bus.on(ModelCatalog.topic, model_catalog.invalidate)
