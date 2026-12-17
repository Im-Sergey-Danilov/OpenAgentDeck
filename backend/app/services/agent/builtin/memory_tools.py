"""
Agent tools over the memory engine: what reached the user, earlier chats and created files, by source and time.
"""
from datetime import datetime, timezone

from app.core.database import database
from app.services.agent.tool import Tool, ToolContext, schema
from app.services.memory.store import MemoryStore


def _date(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


class MemorySearchTool(Tool):
    name = "memory_search"
    description = (
        "Search the user's memory: received emails and messages from connected sources, digests of earlier chats "
        "with you (kind chat) and files and documents you created with their purpose (kind file). Filter by words or "
        "meaning (query), sender, source name, kind (email, message, chat, file), and ISO date range. Use it for "
        "questions like 'what did X send me last week', 'what did we discuss about Y' or 'find the report you made for Z'."
    )
    parameters = schema({
        "query": {"type": "string"}, "sender": {"type": "string"}, "source": {"type": "string"},
        "kind": {"type": "string"}, "since": {"type": "string", "description": "ISO date or datetime"},
        "until": {"type": "string"}, "limit": {"type": "integer"},
    })

    async def run(self, args: dict, ctx: ToolContext) -> str:
        async with database.sessionmaker() as session:
            events = await MemoryStore(session).search(
                ctx.user_id, args.get("query"), args.get("sender"), args.get("source"), args.get("kind"),
                _date(args.get("since")), _date(args.get("until")), int(args.get("limit") or 20))
        return MemoryStore.render(events)


class MemoryOverviewTool(Tool):
    name = "memory_overview"
    description = "Show which sources the user's memory contains, how many items each, and the latest date."
    parameters = schema({})

    async def run(self, args: dict, ctx: ToolContext) -> str:
        async with database.sessionmaker() as session:
            stats = await MemoryStore(session).stats(ctx.user_id)
        return "\n".join(f"{s['source']} / {s['kind']}: {s['count']} items, latest {s['latest']:%Y-%m-%d %H:%M}"
                         for s in stats) or "Memory is empty. The user can connect mail or chat integrations."
