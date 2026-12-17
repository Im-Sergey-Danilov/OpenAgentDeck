"""
Consumes one streamed LLM completion, forwarding text deltas and assembling tool calls and usage.
"""
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

from app.services.llm.client import OpenAICompatibleClient


@dataclass
class StepResult:
    content: str = ""
    reasoning: str = ""
    tool_calls: list[dict] = field(default_factory=list)
    usage: dict | None = None
    finish_reason: str | None = None


class StepStream:
    def __init__(self, client: OpenAICompatibleClient, on_delta: Callable[[str], Awaitable[None]],
                 is_cancelled: Callable[[], Awaitable[bool]],
                 on_reasoning: Callable[[str], Awaitable[None]] | None = None):
        self._client = client
        self._on_delta = on_delta
        self._on_reasoning = on_reasoning
        self._is_cancelled = is_cancelled

    async def run(self, payload: dict) -> StepResult:
        result = StepResult()
        calls: dict[int, dict] = {}
        chunks = 0
        async for chunk in self._client.stream(payload):
            chunks += 1
            if chunks % 25 == 0 and await self._is_cancelled():
                result.finish_reason = "cancelled"
                break
            if chunk.get("usage"):
                result.usage = chunk["usage"]
            for choice in chunk.get("choices") or []:
                delta = choice.get("delta") or {}
                thought = delta.get("reasoning_content") or delta.get("reasoning")
                if isinstance(thought, str) and thought:
                    result.reasoning += thought
                    if self._on_reasoning:
                        await self._on_reasoning(thought)
                if delta.get("content"):
                    result.content += delta["content"]
                    await self._on_delta(delta["content"])
                for call in delta.get("tool_calls") or []:
                    slot = calls.setdefault(call.get("index", 0), {"id": "", "type": "function",
                                                                   "function": {"name": "", "arguments": ""}})
                    if call.get("id"):
                        slot["id"] = call["id"]
                    fn = call.get("function") or {}
                    slot["function"]["name"] += fn.get("name") or ""
                    slot["function"]["arguments"] += fn.get("arguments") or ""
                if choice.get("finish_reason"):
                    result.finish_reason = choice["finish_reason"]
        result.tool_calls = [c for _, c in sorted(calls.items()) if c["function"]["name"]]
        for call in result.tool_calls:
            call["id"] = call["id"] or f"call_{uuid.uuid4().hex[:12]}"
        return result
