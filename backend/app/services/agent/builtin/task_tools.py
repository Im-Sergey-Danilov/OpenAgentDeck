"""
Creative-mode tools: ending the question phase with a brief, and keeping a visible plan during execution.
"""
from app.core.database import database
from app.services.agent.tool import Tool, ToolContext, schema
from app.services.creative.task_service import CreativeTaskService, TaskStatus


class StartTaskTool(Tool):
    name = "start_task"
    description = (
        "Call once you have asked enough questions and the task is fully clear. Pass a complete, self-contained brief "
        "(goal, inputs, constraints, expected output). Execution then continues in the background."
    )
    parameters = schema({"title": {"type": "string"}, "brief": {"type": "string"}}, ["brief"])

    async def run(self, args: dict, ctx: ToolContext) -> str:
        async with database.sessionmaker() as session:
            service = CreativeTaskService(session)
            task = await service.for_chat(ctx.chat_id)
            if not task or task.status != TaskStatus.INTERVIEW:
                return "Error: there is no task waiting to be started in this chat."
            await service.set_status(task, TaskStatus.ACCEPTED, brief=args["brief"])
        await ctx.emit({"type": "task", "status": TaskStatus.ACCEPTED})
        return ("Task accepted. Now tell the user in one or two sentences that you have started, that they can leave, "
                "and that they will be notified when the results are ready. Do not do the work in this reply.")


class UpdatePlanTool(Tool):
    name = "update_plan"
    description = ("Set or update the visible step-by-step plan of the background task. Always send the full list; "
                   "status is one of pending, in_progress, done, skipped.")
    parameters = schema({"steps": {"type": "array", "items": {"type": "object", "properties": {
        "title": {"type": "string"},
        "status": {"type": "string", "enum": ["pending", "in_progress", "done", "skipped"]},
        "note": {"type": "string"}}, "required": ["title", "status"]}}}, ["steps"])

    async def run(self, args: dict, ctx: ToolContext) -> str:
        steps = [{"title": str(s.get("title", ""))[:200], "status": s.get("status", "pending"),
                  "note": str(s.get("note", ""))[:500]} for s in args.get("steps") or []][:20]
        async with database.sessionmaker() as session:
            service = CreativeTaskService(session)
            task = await service.for_chat(ctx.chat_id)
            if not task:
                return "Error: no task in this chat."
            task.plan = steps
            await session.commit()
        await ctx.emit({"type": "task", "status": TaskStatus.RUNNING, "plan": steps})
        done = sum(1 for s in steps if s["status"] in ("done", "skipped"))
        return f"Plan saved ({done}/{len(steps)} steps finished). Continue with the next step."
