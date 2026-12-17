"""
Admin model settings: merges models discovered from connections with their stored visibility and labels,
cached in memory and refreshed live when an admin changes them.
"""
from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import select

from app.core.database import database
from app.models import ModelConfig
from app.services.config_bus import config_bus
from app.services.event_bus import event_bus
from app.services.llm.model_catalog import ModelEntry, model_catalog
from app.services.settings_service import settings_service


@dataclass
class ModelView:
    id: str
    provider: str
    owned_by: str
    name: str
    description: str
    public: bool
    group_ids: list[str]
    enabled: bool
    configured: bool
    sort_order: int


class ModelRegistry:
    topic = "models"

    def __init__(self) -> None:
        self._configs: dict[str, ModelConfig] | None = None

    async def invalidate(self) -> None:
        self._configs = None

    async def _load(self) -> dict[str, ModelConfig]:
        if self._configs is None:
            async with database.sessionmaker() as session:
                rows = (await session.scalars(select(ModelConfig))).all()
            self._configs = {r.model_id: r for r in rows}
        return self._configs

    def _view(self, entry: ModelEntry, config: ModelConfig | None) -> ModelView:
        default_public = bool(settings_service.get("agent", "new_models_public"))
        return ModelView(
            id=entry.id, provider=entry.provider_name, owned_by=entry.owned_by,
            name=(config.display_name if config and config.display_name else entry.id),
            description=config.description if config else "",
            public=config.public if config else default_public,
            group_ids=list(config.group_ids or []) if config else [],
            enabled=config.enabled if config else True,
            configured=config is not None,
            sort_order=config.sort_order if config else 0,
        )

    async def all(self) -> list[ModelView]:
        configs = await self._load()
        views = [self._view(entry, configs.get(entry.id)) for entry in await model_catalog.list()]
        return sorted(views, key=lambda v: (v.sort_order, v.name.lower()))

    async def save(self, model_id: str, data: dict) -> None:
        async with database.sessionmaker() as session:
            config = await session.get(ModelConfig, model_id) or ModelConfig(
                model_id=model_id, public=bool(settings_service.get("agent", "new_models_public")))
            for field in ("display_name", "description", "public", "group_ids", "enabled", "sort_order"):
                if field in data and data[field] is not None:
                    setattr(config, field, data[field])
            session.add(config)
            await session.commit()
        await config_bus.notify(self.topic)
        self._configs = None
        await event_bus.broadcast({"type": "settings_changed", "section": "agent"})


model_registry = ModelRegistry()
config_bus.on(ModelRegistry.topic, model_registry.invalidate)
