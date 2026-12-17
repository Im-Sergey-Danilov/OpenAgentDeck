"""
Pauses an agent run until the user approves or denies a tool call, and carries cancel requests.
"""
from redis.exceptions import TimeoutError as RedisTimeoutError

from app.core.redis import redis_client


class ApprovalGate:
    @staticmethod
    def _key(run_id: str, call_id: str) -> str:
        return f"aui:approval:{run_id}:{call_id}"

    @staticmethod
    def _cancel_key(run_id: str) -> str:
        return f"aui:cancel:{run_id}"

    async def wait(self, run_id: str, call_id: str, timeout: int = 24 * 3600) -> str:
        waited = 0
        while waited < timeout:
            try:
                result = await redis_client.blpop([self._key(run_id, call_id)], timeout=5)
            except RedisTimeoutError:
                result = None
            if result:
                return result[1]
            if await self.is_cancelled(run_id):
                return "cancelled"
            waited += 5
        return "timeout"

    async def resolve(self, run_id: str, call_id: str, decision: str) -> None:
        key = self._key(run_id, call_id)
        await redis_client.rpush(key, decision)
        await redis_client.expire(key, 3600)

    async def cancel(self, run_id: str) -> None:
        await redis_client.set(self._cancel_key(run_id), "1", ex=3600)

    async def is_cancelled(self, run_id: str) -> bool:
        return bool(await redis_client.exists(self._cancel_key(run_id)))


approval_gate = ApprovalGate()
