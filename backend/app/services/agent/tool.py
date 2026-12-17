"""
Tool abstraction the agent can call: JSON-schema spec, approval policy and async execution.
"""
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass


async def _no_emit(event: dict) -> None:
    return None


@dataclass
class ToolContext:
    user_id: str
    chat_id: str
    run_id: str
    emit: Callable[[dict], Awaitable[None]] = _no_emit


class Tool(ABC):
    name: str
    description: str
    parameters: dict
    requires_approval: bool = False
    source: str = "builtin"

    def spec(self) -> dict:
        return {
            "type": "function",
            "function": {"name": self.name, "description": self.description, "parameters": self.parameters},
        }

    @abstractmethod
    async def run(self, args: dict, ctx: ToolContext) -> str: ...


class FunctionTool(Tool):
    def __init__(self, name: str, description: str, parameters: dict,
                 handler: Callable[[dict], Awaitable[str]], requires_approval: bool = False, source: str = "builtin"):
        self.name = name
        self.description = description
        self.parameters = parameters
        self.requires_approval = requires_approval
        self.source = source
        self._handler = handler

    async def run(self, args: dict, ctx: ToolContext) -> str:
        return await self._handler(args)


def schema(properties: dict, required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": properties, "required": required or []}
