"""
Lifecycle of creative-mode tasks: interview → accepted → running → done/failed.
"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CreativeTask
from app.models.base import utcnow


class TaskStatus:
    INTERVIEW = "interview"
    ACCEPTED = "accepted"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class CreativeTaskService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def for_chat(self, chat_id: str) -> CreativeTask | None:
        return await self.session.scalar(select(CreativeTask).where(CreativeTask.chat_id == chat_id))

    async def create(self, user_id: str, chat_id: str) -> CreativeTask:
        task = CreativeTask(user_id=user_id, chat_id=chat_id, status=TaskStatus.INTERVIEW)
        self.session.add(task)
        await self.session.commit()
        return task

    async def list_for_user(self, user_id: str) -> list[CreativeTask]:
        query = select(CreativeTask).where(CreativeTask.user_id == user_id).order_by(CreativeTask.created_at.desc())
        return list((await self.session.scalars(query)).all())

    async def set_status(self, task: CreativeTask, status: str, brief: str | None = None, result: str | None = None) -> None:
        task.status = status
        if brief is not None:
            task.brief = brief
        if result is not None:
            task.result = result
        if status in (TaskStatus.DONE, TaskStatus.FAILED):
            task.finished_at = utcnow()
        await self.session.commit()


BRIEF_PROMPT = (
    "Write a complete, self-contained brief for the task discussed below, so that someone who did not read the "
    "conversation can carry it out: goal, context, inputs/sources, constraints, exact deliverables and formats, "
    "acceptance criteria. Where the user did not answer, use the defaults that were proposed. Use the user's language."
)


async def write_brief(user_id: str, chat_id: str, model: str | None, transcript: str) -> str:
    from app.services.completion_helper import completion_helper
    messages = [{"role": "system", "content": BRIEF_PROMPT}, {"role": "user", "content": transcript[-60000:]}]
    return await completion_helper.run(user_id, messages, "creative", model, chat_id, max_tokens=1500)
