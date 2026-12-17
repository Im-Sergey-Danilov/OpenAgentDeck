"""
Agent tool that hands a file from the user's sandbox workspace to the chat as a downloadable attachment.
"""
from app.core.database import database
from app.models import User
from app.services.agent.tool import Tool, ToolContext, schema
from app.services.file_service import FileService
from app.services.sandbox.workspace_service import WorkspaceService


class ShareWorkspaceFileTool(Tool):
    name = "share_workspace_file"
    description = ("Attach a file from the sandbox /workspace to the chat so the user can download it "
                   "(e.g. a CSV, chart image or archive produced with run_command).")
    parameters = schema({"path": {"type": "string", "description": "Path inside /workspace, e.g. /report.csv"}}, ["path"])

    async def run(self, args: dict, ctx: ToolContext) -> str:
        path = args["path"].removeprefix("/workspace")
        data, name = WorkspaceService(ctx.user_id).read(path)
        async with database.sessionmaker() as session:
            stored = await FileService(session).upload(await session.get(User, ctx.user_id), name, data, ctx.chat_id)
        await ctx.emit({"type": "file", "file": {"id": stored.id, "filename": stored.filename, "size": stored.size}})
        return f"Shared {name} with the user as file {stored.id}."
