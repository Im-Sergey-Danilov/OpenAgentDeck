"""
Per-user and broadcast notification channel (announcements, theme changes, finished runs).
"""
import json
from collections.abc import AsyncIterator

from redis.exceptions import ConnectionError as RedisConnectionError, TimeoutError as RedisTimeoutError

from app.core.redis import BLOCKING_READ_SECONDS, redis_client


class EventBus:
    broadcast_channel = "aui:events:all"

    @staticmethod
    def user_channel(user_id: str) -> str:
        return f"aui:events:user:{user_id}"

    async def to_user(self, user_id: str, event: dict) -> None:
        await redis_client.publish(self.user_channel(user_id), json.dumps(event))

    async def broadcast(self, event: dict) -> None:
        await redis_client.publish(self.broadcast_channel, json.dumps(event))

    async def subscribe(self, user_id: str) -> AsyncIterator[dict]:
        pubsub = redis_client.pubsub()
        await pubsub.subscribe(self.broadcast_channel, self.user_channel(user_id))
        try:
            while True:
                try:
                    message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=BLOCKING_READ_SECONDS)
                except (RedisTimeoutError, RedisConnectionError):
                    message = None
                yield json.loads(message["data"]) if message else {"type": "ping"}
        finally:
            await pubsub.unsubscribe()
            await pubsub.aclose()


event_bus = EventBus()
