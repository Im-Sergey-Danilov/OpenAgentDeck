"""
Background synchronisation that pulls new items from every user's memory-capable connectors.
"""
import asyncio
import logging
import time

from sqlalchemy import select

from app.core.database import database
from app.core.redis import redis_client
from app.models import ConnectorInstance, MemoryCursor, UserCredential
from app.services.credential_service import CredentialService
from app.services.memory.source import MemorySource
from app.services.memory.store import MemoryStore
from app.services.settings_service import settings_service

log = logging.getLogger(__name__)


class MemoryIngestor:
    lock_key = "aui:memory:lock"

    def __init__(self) -> None:
        self._task: asyncio.Task | None = None
        self._last_run = 0.0

    async def sync_user_source(self, user_id: str, instance: ConnectorInstance) -> int:
        async with database.sessionmaker() as session:
            connector = await CredentialService(session).build_connector(user_id, instance)
            if not isinstance(connector, MemorySource):
                return 0
            cursor = await session.get(MemoryCursor, (user_id, instance.id))
            if cursor is None:
                cursor = MemoryCursor(user_id=user_id, source_id=instance.id, cursor="")
                session.add(cursor)
            try:
                items, new_cursor = await connector.fetch_memory(cursor.cursor)
                added = await MemoryStore(session).add(user_id, instance.id, instance.name, items)
                cursor.cursor, cursor.last_error = new_cursor, ""
            except Exception as exc:
                log.warning("memory sync %s/%s failed: %s", user_id, instance.name, exc)
                cursor.last_error, added = str(exc)[:1000], 0
            await session.commit()
            return added

    async def sync_user(self, user_id: str) -> int:
        async with database.sessionmaker() as session:
            query = (select(ConnectorInstance).join(UserCredential, UserCredential.instance_id == ConnectorInstance.id)
                     .where(UserCredential.user_id == user_id, ConnectorInstance.enabled.is_(True)))
            instances = (await session.scalars(query)).all()
        return sum([await self.sync_user_source(user_id, i) for i in instances])

    async def sync_all(self) -> None:
        async with database.sessionmaker() as session:
            query = (select(UserCredential.user_id, ConnectorInstance)
                     .join(ConnectorInstance, UserCredential.instance_id == ConnectorInstance.id)
                     .where(ConnectorInstance.enabled.is_(True)))
            pairs = (await session.execute(query)).all()
        for user_id, instance in pairs:
            await self.sync_user_source(user_id, instance)
        async with database.sessionmaker() as session:
            await MemoryStore(session).prune(int(settings_service.get("memory", "retention_days")))

    async def _loop(self) -> None:
        while True:
            try:
                await asyncio.sleep(60)
                cfg = settings_service.section("memory")
                if not cfg["enabled"] or time.monotonic() - self._last_run < int(cfg["interval_minutes"]) * 60:
                    continue
                if not await redis_client.set(self.lock_key, "1", nx=True, ex=int(cfg["interval_minutes"]) * 60):
                    continue
                self._last_run = time.monotonic()
                await self.sync_all()
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("memory ingestion failed")

    def start(self) -> None:
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()


memory_ingestor = MemoryIngestor()
