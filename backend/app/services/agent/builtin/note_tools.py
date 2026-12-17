"""
Agent tools to save a note about the user for future chats and to forget an outdated one.
"""
from app.core.database import database
from app.services.agent.tool import Tool, ToolContext, schema
from app.services.event_bus import event_bus
from app.services.notes.note_service import NoteService


class RememberTool(Tool):
    name = "remember"
    description = (
        "Save a short note about the user that you will see in all future chats: a lasting fact, preference or "
        "decision, or anything the user asks you to remember. One self-contained sentence per call."
    )
    parameters = schema({"note": {"type": "string"}}, ["note"])

    async def run(self, args: dict, ctx: ToolContext) -> str:
        async with database.sessionmaker() as session:
            note = await NoteService(session).add(ctx.user_id, str(args.get("note", "")), "agent", ctx.chat_id)
        if not note:
            return "Already noted."
        await event_bus.to_user(ctx.user_id, {"type": "notes_added", "chat_id": ctx.chat_id, "notes": [note.content]})
        return f"Noted [{note.id[:8]}]."


class ForgetTool(Tool):
    name = "forget"
    description = "Delete one of your notes about the user, by the id shown in brackets, when it is wrong or the user asks."
    parameters = schema({"id": {"type": "string"}}, ["id"])

    async def run(self, args: dict, ctx: ToolContext) -> str:
        async with database.sessionmaker() as session:
            service = NoteService(session)
            note = await service.find(ctx.user_id, str(args.get("id", "")))
            if not note:
                return "No note with that id."
            await service.remove(ctx.user_id, note.id)
        return "Forgotten."
