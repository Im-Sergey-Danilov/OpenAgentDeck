"""
Assembles the tools one user may use in a run: built-in document/file tools, web search, memory, notes, knowledge,
creative-mode control, their configured connectors, custom functions and the sandbox.
"""
import asyncio
import logging
from dataclasses import dataclass, field

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Chat, User
from app.services.agent.builtin.document_tools import DOCUMENT_TOOLS
from app.services.agent.builtin.knowledge_tools import KnowledgeSearchTool
from app.services.agent.builtin.memory_tools import MemoryOverviewTool, MemorySearchTool
from app.services.agent.builtin.note_tools import ForgetTool, RememberTool
from app.services.agent.builtin.task_tools import StartTaskTool, UpdatePlanTool
from app.services.agent.builtin.web_tools import FetchUrlTool, WebSearchTool
from app.services.agent.tool import Tool
from app.services.chat_service import ChatService
from app.services.connector_service import ConnectorService
from app.services.credential_service import CredentialService
from app.services.functions.function_service import FunctionService
from app.services.knowledge.knowledge_service import KnowledgeService
from app.services.functions.function_tool import CustomFunctionTool
from app.services.sandbox.policy import sandbox_policy
from app.services.sandbox.terminal_tool import RunCommandTool
from app.services.sandbox.workspace_tools import ShareWorkspaceFileTool
from app.services.settings_service import settings_service

log = logging.getLogger(__name__)


@dataclass
class ToolSet:
    tools: dict[str, Tool]
    systems: list[str] = field(default_factory=list)


class ToolRegistry:
    prepare_timeout = 10

    async def build(self, session: AsyncSession, user: User, chat: Chat, phase: str = "chat") -> ToolSet:
        tools: list[Tool] = [cls() for cls in DOCUMENT_TOOLS]
        systems: list[str] = []
        tools.append(FetchUrlTool())
        if WebSearchTool.configured():
            tools.append(WebSearchTool())
        if settings_service.get("memory", "enabled"):
            tools += [MemorySearchTool(), MemoryOverviewTool()]
        if settings_service.get("notes", "enabled") and not await ChatService(session).is_team(chat):
            tools += [RememberTool(), ForgetTool()]
        if settings_service.get("knowledge", "enabled"):
            bases = await KnowledgeService(session).readable(user)
            if bases:
                tools.append(KnowledgeSearchTool(bases))
                systems += [f"Knowledge base “{b.name}”: {b.description or 'internal documents'} "
                            f"(search it with knowledge_search)" for b in bases]
        if phase == "interview":
            tools.append(StartTaskTool())
        if phase == "execution":
            tools.append(UpdatePlanTool())
        credentials = CredentialService(session)
        for instance in await ConnectorService(session).available_for(user):
            try:
                connector = await credentials.build_connector(user.id, instance)
                if connector:
                    await asyncio.wait_for(connector.prepare(), timeout=self.prepare_timeout)
                    built = connector.tools()
                    tools.extend(built)
                    if built:
                        about = instance.description.strip() or connector.description
                        systems.append(f"{instance.name} ({connector.title}): {about} "
                                       f"Tools are prefixed '{connector.tool_prefix}__'.")
            except Exception:
                log.warning("connector %s unavailable for this run", instance.name, exc_info=True)
        tools += [CustomFunctionTool(f) for f in await FunctionService(session).available_for(user)]
        if sandbox_policy.allowed(user):
            tools += [RunCommandTool(), ShareWorkspaceFileTool()]
        return ToolSet({tool.name: tool for tool in tools}, systems)


tool_registry = ToolRegistry()
