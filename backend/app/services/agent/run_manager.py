"""
Starts agent runs as background tasks independent of any HTTP connection, and cancels them.
"""
import asyncio

from app.models.base import new_id
from app.services.agent.runner import AgentRunner
from app.services.approval_gate import approval_gate


class RunManager:
    def __init__(self) -> None:
        self._tasks: dict[str, asyncio.Task] = {}

    def new_run_id(self) -> str:
        return new_id()

    def start(self, run_id: str, chat_id: str, user_id: str, message_id: str, model: str,
              phase: str = "chat", origin: str = "web") -> None:
        runner = AgentRunner(run_id, chat_id, user_id, message_id, model, phase, origin)
        task = asyncio.create_task(runner.run())
        self._tasks[run_id] = task
        task.add_done_callback(lambda _: self._tasks.pop(run_id, None))

    async def cancel(self, run_id: str) -> None:
        await approval_gate.cancel(run_id)

    async def shutdown(self) -> None:
        for task in list(self._tasks.values()):
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks.values(), return_exceptions=True)


run_manager = RunManager()
