"""
Executes one agent run in the background: streams LLM steps, runs tools with approvals, persists messages
and usage, publishes every event to the run stream, and drives creative-mode phase transitions.
"""
import asyncio
import json
import logging
import re

from app.core.database import database
from app.models import Chat, Message, MessageStatus, User
from app.models.base import utcnow
from app.schemas.chat import MessageOut
from app.services.agent.activity_labels import activity_label
from app.services.agent.prompt_builder import PromptContext, prompt_builder
from app.services.agent.step_stream import StepResult, StepStream
from app.services.agent.tool import Tool, ToolContext
from app.services.agent.tool_registry import tool_registry
from app.services.approval_gate import approval_gate
from app.services.chat_service import ChatService
from app.services.compression_service import compression_service
from app.services.creative.task_service import CreativeTaskService, TaskStatus
from app.services.document_service import DocumentService
from app.services.event_bus import event_bus
from app.services.file_service import FileService
from app.services.llm.client import LLMError
from app.services.llm.model_catalog import model_catalog
from app.services.llm.token_counter import token_counter
from app.services.memory.chat_recorder import chat_recorder
from app.services.notes.note_extractor import note_extractor
from app.services.notes.note_service import NoteService
from app.services.notification_service import notification_service
from app.services.run_stream import run_stream
from app.services.settings_service import settings_service
from app.services.title_service import title_service
from app.services.usage_service import UsageService

log = logging.getLogger(__name__)


EXECUTION_KICKOFF = (
    "Start working on the task now, following the brief. Begin with update_plan, then carry out every step with the "
    "tools, keep the plan updated, and end with the final report."
)


class RunCancelled(Exception):
    pass


class AgentRunner:
    tool_timeout = 300
    max_tool_output = 40000

    def __init__(self, run_id: str, chat_id: str, user_id: str, message_id: str, model: str,
                 phase: str = "chat", origin: str = "web"):
        self.run_id = run_id
        self.chat_id = chat_id
        self.user_id = user_id
        self.message_id = message_id
        self.model = model
        self.phase = phase
        self.origin = origin
        self.ctx = ToolContext(user_id, chat_id, run_id, self.emit)
        self.final_text = ""
        self.partial = ""
        self.kickoff_at: int | None = None
        self.systems: list[str] = []
        self.uses_notes = False
        self.private = True
        self.started_at = utcnow()

    async def emit(self, event: dict) -> None:
        await run_stream.append(self.run_id, event)

    async def _emit_message(self, kind: str, message: Message) -> None:
        await self.emit({"type": kind, "message": MessageOut.model_validate(message).as_event()})

    async def _cancelled(self) -> bool:
        return await approval_gate.is_cancelled(self.run_id)

    async def _load(self) -> tuple[User, Chat, list[Message]]:
        async with database.sessionmaker() as session:
            user = await session.get(User, self.user_id)
            chat = await session.get(Chat, self.chat_id)
            messages = await ChatService(session).messages(self.chat_id, chat.summary_upto_seq)
            return user, chat, messages

    async def _update_message(self, message_id: str, **fields) -> Message:
        async with database.sessionmaker() as session:
            message = await session.get(Message, message_id)
            for key, value in fields.items():
                setattr(message, key, value)
            await session.commit()
            return message

    async def _new_message(self, **fields) -> Message:
        async with database.sessionmaker() as session:
            chat = await session.get(Chat, self.chat_id)
            return await ChatService(session).add_message(chat, run_id=self.run_id, **fields)

    async def _context(self, user: User, chat: Chat, messages: list[Message], tools: dict[str, Tool]) -> PromptContext:
        async with database.sessionmaker() as session:
            chats = ChatService(session)
            members = await chats.members(chat) if await chats.is_team(chat) else [user]
            file_ids = [f for m in messages for f in (m.attachments or [])]
            files = await FileService(session).by_ids(file_ids)
            documents = await DocumentService(session).for_chat(chat.id)
            task = await CreativeTaskService(session).for_chat(chat.id) if chat.mode == "creative" else None
            notes = NoteService.render(await NoteService(session).list(user.id)) if "remember" in tools else ""
        recent = await chat_recorder.recent_block(user.id, chat.id) if len(members) == 1 else ""
        return PromptContext(user=user, chat=chat, phase=self.phase, tool_names=list(tools),
                             authors={m.id: m.name for m in members}, files=files, documents=documents,
                             brief=task.brief if task else "", systems=self.systems, notes=notes, recent_chats=recent)

    async def _build_payload(self, user: User, tools: dict[str, Tool]) -> dict:
        _, chat, messages = await self._load()
        ctx = await self._context(user, chat, messages, tools)
        history = prompt_builder.history(messages, ctx)
        if compression_service.needs_compression(history):
            await self.emit({"type": "status", "text": "Compressing context"})
            if await compression_service.compress(self.chat_id, self.user_id, self.model):
                _, chat, messages = await self._load()
                ctx.chat = chat
                history = prompt_builder.history(messages, ctx)
                await self.emit({"type": "status", "text": "Context compressed"})
        if self.phase == "execution":
            if self.kickoff_at is None:
                self.kickoff_at = len(history)
            history.insert(min(self.kickoff_at, len(history)), {"role": "user", "content": EXECUTION_KICKOFF})
        system = {"role": "system", "content": prompt_builder.system_prompt(ctx)}
        payload = {"model": self.model, "messages": [system, *history], "user": self.user_id}
        if tools:
            payload["tools"] = [t.spec() for t in tools.values()]
        return payload

    async def _record_usage(self, payload: dict, step: StepResult) -> tuple[int, int]:
        usage = step.usage or {}
        prompt = usage.get("prompt_tokens") or token_counter.count_messages(payload["messages"], payload.get("tools"))
        completion = usage.get("completion_tokens") or token_counter.count_text(
            step.content + json.dumps(step.tool_calls) if step.tool_calls else step.content)
        async with database.sessionmaker() as session:
            await UsageService(session).record(self.user_id, "chat", self.model, prompt, completion,
                                               self.chat_id, estimated=not usage)
        return prompt, completion

    async def _approve(self, call: dict, tool: Tool) -> bool:
        async with database.sessionmaker() as session:
            chat = await session.get(Chat, self.chat_id)
            if chat.auto_approve or not tool.requires_approval:
                return True
        await self._update_message(self.message_id, status=MessageStatus.WAITING)
        event = {"type": "approval_request", "message_id": self.message_id, "call_id": call["id"],
                 "tool": tool.name, "source": tool.source, "arguments": call["function"]["arguments"]}
        await self.emit(event)
        await event_bus.to_user(self.user_id, {"type": "approval_needed", "chat_id": self.chat_id})
        if self.origin != "telegram" and self.phase == "execution":
            await notification_service.approval_needed(self.user_id, self.run_id, event)
        decision = await approval_gate.wait(self.run_id, call["id"])
        await self._update_message(self.message_id, status=MessageStatus.DONE)
        await self.emit({"type": "approval_result", "call_id": call["id"], "decision": decision})
        if decision == "cancelled":
            raise RunCancelled()
        if decision == "always":
            async with database.sessionmaker() as session:
                chat = await session.get(Chat, self.chat_id)
                chat.auto_approve = True
                await session.commit()
            await event_bus.to_user(self.user_id, {"type": "chat_updated", "chat_id": self.chat_id, "auto_approve": True})
        return decision in ("approve", "always")

    async def _execute(self, call: dict, tools: dict[str, Tool]) -> str:
        tool = tools.get(call["function"]["name"])
        if not tool:
            return f"Error: unknown tool {call['function']['name']}"
        try:
            args = json.loads(call["function"]["arguments"] or "{}")
        except json.JSONDecodeError:
            return "Error: arguments are not valid JSON"
        label = activity_label(tool.name, args, tool.source)
        await self.emit({"type": "tool_start", "call_id": call["id"], "name": tool.name, "label": label})
        if not await self._approve(call, tool):
            return "The user denied this action. Do not retry it unless the user asks."
        try:
            output = await asyncio.wait_for(tool.run(args, self.ctx), timeout=self.tool_timeout)
        except asyncio.TimeoutError:
            return "Error: tool timed out"
        except Exception as exc:
            log.warning("tool %s failed: %s", tool.name, exc)
            return f"Error: {exc}"
        return output if len(output) <= self.max_tool_output else output[: self.max_tool_output] + "\n...[truncated]"

    async def _step(self, user: User, tools: dict[str, Tool]) -> bool:
        await self.emit({"type": "status", "text": "Preparing context"})
        payload = await self._build_payload(user, tools)
        message = await self._update_message(self.message_id, status=MessageStatus.RUNNING)
        await self._emit_message("message_start", message)
        await self.emit({"type": "status", "text": "Thinking"})

        self.partial = ""

        async def on_delta(text: str) -> None:
            self.partial += text
            await self.emit({"type": "delta", "message_id": self.message_id, "content": text})

        async def on_reasoning(text: str) -> None:
            await self.emit({"type": "reasoning", "message_id": self.message_id, "content": text})

        stream = StepStream(await model_catalog.client_for(self.model), on_delta, self._cancelled, on_reasoning)
        try:
            step = await stream.run(payload)
        except LLMError as exc:
            if not payload.get("tools") or not re.search(r"tool|input_schema|function", str(exc), re.I):
                raise
            log.warning("model rejected tool definitions, retrying without tools: %s", str(exc)[:300])
            await self.emit({"type": "status", "text": "An integration's tools were rejected by the model; answering without tools"})
            payload = {k: v for k, v in payload.items() if k != "tools"}
            step = await stream.run(payload)
        prompt, completion = await self._record_usage(payload, step)
        message = await self._update_message(
            self.message_id, content=step.content, tool_calls=step.tool_calls or None,
            status=MessageStatus.DONE, prompt_tokens=prompt, completion_tokens=completion,
            reasoning=step.reasoning or None,
        )
        if step.content:
            self.final_text = step.content
        await self._emit_message("message_end", message)
        if step.finish_reason == "cancelled":
            raise RunCancelled()
        if not step.tool_calls:
            return False
        for call in step.tool_calls:
            output = await self._execute(call, tools)
            tool_message = await self._new_message(role="tool", content=output, tool_call_id=call["id"],
                                                   name=call["function"]["name"], status=MessageStatus.DONE)
            await self._emit_message("tool_result", tool_message)
            if await self._cancelled():
                raise RunCancelled()
        next_message = await self._new_message(role="assistant", content="", model=self.model,
                                               status=MessageStatus.RUNNING)
        self.message_id = next_message.id
        return True

    def _max_steps(self) -> int:
        key = ("creative", "max_steps") if self.phase == "execution" else ("agent", "max_steps")
        return int(settings_service.get(*key))

    async def _watch_cancel(self, task: asyncio.Task) -> None:
        while not task.done():
            await asyncio.sleep(0.4)
            if await approval_gate.is_cancelled(self.run_id):
                task.cancel()
                return

    async def run(self) -> None:
        outcome = "error"
        watcher = asyncio.create_task(self._watch_cancel(asyncio.current_task()))
        try:
            if not await model_catalog.client_for(self.model):
                raise RuntimeError(f"Model '{self.model}' is not available")
            user, chat, _ = await self._load()
            async with database.sessionmaker() as session:
                toolset = await tool_registry.build(session, user, chat, self.phase)
            self.systems = toolset.systems
            self.uses_notes = "remember" in toolset.tools
            async with database.sessionmaker() as session:
                self.private = not await ChatService(session).is_team(chat)
            tools = toolset.tools
            for _ in range(self._max_steps()):
                if not await self._step(user, tools):
                    break
            else:
                await self._update_message(self.message_id, status=MessageStatus.DONE,
                                           content="Stopped: the maximum number of tool steps was reached.")
            await self.emit({"type": "done"})
            outcome = "done"
            await self._after_done(chat)
        except (RunCancelled, asyncio.CancelledError):
            current = asyncio.current_task()
            if current and current.cancelling():
                current.uncancel()
            outcome = "cancelled"
            fields = {"status": MessageStatus.CANCELLED}
            if self.partial:
                fields["content"] = self.partial
            message = await self._update_message(self.message_id, **fields)
            await self._emit_message("message_end", message)
            await self.emit({"type": "cancelled"})
        except Exception as exc:
            log.exception("run %s failed", self.run_id)
            await self._update_message(self.message_id, status=MessageStatus.ERROR)
            await self.emit({"type": "error", "message_id": self.message_id, "error": str(exc)})
        finally:
            watcher.cancel()
            await self._finish(outcome)

    async def _finish(self, outcome: str) -> None:
        async with database.sessionmaker() as session:
            chat = await session.get(Chat, self.chat_id)
            members = await ChatService(session).member_ids(chat) if chat else [self.user_id]
        for member_id in members:
            await event_bus.to_user(member_id, {"type": "run_finished", "chat_id": self.chat_id})
        if self.phase == "execution":
            await self._finish_task(outcome)

    async def _finish_task(self, outcome: str) -> None:
        async with database.sessionmaker() as session:
            service = CreativeTaskService(session)
            task = await service.for_chat(self.chat_id)
            chat = await session.get(Chat, self.chat_id)
            if not task:
                return
            status = TaskStatus.DONE if outcome == "done" else TaskStatus.FAILED
            await service.set_status(task, status, result=self.final_text)
        verb = "finished" if status == TaskStatus.DONE else "failed"
        summary = self.final_text[:1500] if status == TaskStatus.DONE else ""
        await notification_service.notify(self.user_id, f"Task “{chat.title}” {verb}.\n\n{summary}".strip(),
                                          self.chat_id, "task")

    async def _after_done(self, chat: Chat) -> None:
        if chat.title in ("New chat", "Telegram", "Creative task"):
            _, _, messages = await self._load()
            first_user = next((m.content for m in messages if m.role == "user"), "")
            last_answer = next((m.content for m in reversed(messages) if m.role == "assistant" and m.content), "")
            asyncio.create_task(title_service.generate(self.chat_id, self.user_id, self.model, first_user, last_answer))
        user, user_text, answer = await self._last_exchange()
        if self.phase != "execution" and self.uses_notes:
            asyncio.create_task(note_extractor.after_run(user, self.chat_id, self.model, user_text, answer))
        if self.private:
            exchange = f"User: {user_text[:3000]}\n\nAssistant: {answer[:3000]}"
            asyncio.create_task(chat_recorder.record(self.user_id, self.chat_id, self.model, self.started_at, exchange))
        if self.phase == "interview":
            await self._maybe_start_execution()

    async def _last_exchange(self) -> tuple[User, str, str]:
        user, _, messages = await self._load()
        start = next((i for i, m in enumerate(messages) if m.run_id == self.run_id), len(messages))
        user_text = next((m.content for m in reversed(messages[:start + 1]) if m.role == "user"), "")
        answer = next((m.content for m in reversed(messages) if m.role == "assistant" and m.content), self.final_text)
        return user, user_text, answer

    async def _maybe_start_execution(self) -> None:
        async with database.sessionmaker() as session:
            service = CreativeTaskService(session)
            task = await service.for_chat(self.chat_id)
            if not task or task.status != TaskStatus.ACCEPTED:
                return
            await service.set_status(task, TaskStatus.RUNNING)
            user = await session.get(User, self.user_id)
            chat = await session.get(Chat, self.chat_id)
        asyncio.create_task(self._start_execution(user, chat))

    async def _start_execution(self, user: User, chat: Chat) -> None:
        from app.services.agent.run_starter import RunStarter
        await asyncio.sleep(0.5)
        async with database.sessionmaker() as session:
            chat = await session.get(Chat, chat.id)
            started = await RunStarter(session).start(user, chat, "", self.model, phase="execution", origin=self.origin)
        await event_bus.to_user(self.user_id, {"type": "chat_activity", "chat_id": self.chat_id, "run_id": started.run_id})
