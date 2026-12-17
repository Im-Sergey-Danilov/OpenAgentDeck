"""
Agent tool that runs shell commands inside the caller's isolated sandbox.
"""
from app.services.agent.tool import Tool, ToolContext, schema
from app.services.sandbox.bubblewrap import sandbox
from app.services.sandbox.policy import sandbox_policy


class RunCommandTool(Tool):
    name = "run_command"
    description = (
        "Run a shell command in the user's private Linux sandbox. The working directory /workspace persists "
        "between calls; /tmp is private too. Use it for calculations, file processing and scripts."
    )
    parameters = schema({"command": {"type": "string", "description": "Shell command to execute"}}, ["command"])
    requires_approval = True

    async def run(self, args: dict, ctx: ToolContext) -> str:
        limits = sandbox_policy.limits()
        result = await sandbox.run(ctx.user_id, args["command"], limits.timeout, limits.network, limits.memory_mb)
        return result.render()
