"""
Durable event stream of a single agent run stored in Redis Streams, replayable by late subscribers.
"""
import json
from collections.abc import AsyncIterator

from redis.exceptions import ConnectionError as RedisConnectionError, TimeoutError as RedisTimeoutError

from app.core.redis import BLOCKING_READ_SECONDS, redis_client


class RunStream:
    ttl_seconds = 6 * 3600
    terminal_types = {"done", "error", "cancelled"}

    @staticmethod
    def key(run_id: str) -> str:
        return f"aui:run:{run_id}"

    async def append(self, run_id: str, event: dict) -> None:
        key = self.key(run_id)
        await redis_client.xadd(key, {"e": json.dumps(event)}, maxlen=20000, approximate=True)
        await redis_client.expire(key, self.ttl_seconds)

    async def exists(self, run_id: str) -> bool:
        return bool(await redis_client.exists(self.key(run_id)))

    async def follow(self, run_id: str, last_id: str = "0") -> AsyncIterator[tuple[str, dict]]:
        key = self.key(run_id)
        while True:
            try:
                result = await redis_client.xread({key: last_id}, block=BLOCKING_READ_SECONDS * 1000, count=200)
            except (RedisTimeoutError, RedisConnectionError):
                yield last_id, {"type": "ping"}
                continue
            if not result:
                if not await redis_client.exists(key):
                    return
                yield last_id, {"type": "ping"}
                continue
            for entry_id, fields in result[0][1]:
                last_id = entry_id
                event = json.loads(fields["e"])
                yield entry_id, event
                if event.get("type") in self.terminal_types:
                    return


run_stream = RunStream()
