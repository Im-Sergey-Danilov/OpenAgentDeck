"""
Cross-instance config invalidation over Redis pub/sub, so admin changes apply without restarts.
"""
import asyncio
import logging
from collections.abc import Awaitable, Callable

from app.core.redis import redis_client

log = logging.getLogger(__name__)
Handler = Callable[[], Awaitable[None]]


class ConfigBus:
    channel = "aui:config"

    def __init__(self) -> None:
        self._handlers: dict[str, list[Handler]] = {}
        self._task: asyncio.Task | None = None

    def on(self, topic: str, handler: Handler) -> None:
        self._handlers.setdefault(topic, []).append(handler)

    async def notify(self, topic: str) -> None:
        await self._dispatch(topic)
        await redis_client.publish(self.channel, topic)

    async def _dispatch(self, topic: str) -> None:
        for handler in self._handlers.get(topic, []):
            try:
                await handler()
            except Exception:
                log.exception("config handler failed for %s", topic)

    async def _listen(self) -> None:
        while True:
            try:
                pubsub = redis_client.pubsub()
                await pubsub.subscribe(self.channel)
                async for message in pubsub.listen():
                    if message["type"] == "message":
                        await self._dispatch(message["data"])
            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("config bus listener crashed, retrying")
                await asyncio.sleep(2)

    def start(self) -> None:
        self._task = asyncio.create_task(self._listen())

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()


config_bus = ConfigBus()
