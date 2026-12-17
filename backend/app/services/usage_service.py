"""
Records token usage of every LLM call and aggregates it per user and model.
"""
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import UsageRecord, User
from app.models.base import utcnow


class UsageService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def record(self, user_id: str, source: str, model: str, prompt: int, completion: int,
                     chat_id: str | None = None, estimated: bool = False) -> None:
        self.session.add(UsageRecord(
            user_id=user_id, source=source, model=model, chat_id=chat_id,
            prompt_tokens=prompt, completion_tokens=completion, estimated=estimated,
        ))
        await self.session.commit()

    def _window(self, days: int):
        return UsageRecord.created_at >= utcnow() - timedelta(days=days)

    async def for_user(self, user_id: str, days: int = 30) -> dict:
        query = (
            select(UsageRecord.model, func.sum(UsageRecord.prompt_tokens), func.sum(UsageRecord.completion_tokens), func.count())
            .where(UsageRecord.user_id == user_id, self._window(days))
            .group_by(UsageRecord.model)
        )
        rows = (await self.session.execute(query)).all()
        by_model = [{"model": m, "prompt_tokens": p or 0, "completion_tokens": c or 0, "calls": n} for m, p, c, n in rows]
        return {
            "days": days,
            "prompt_tokens": sum(r["prompt_tokens"] for r in by_model),
            "completion_tokens": sum(r["completion_tokens"] for r in by_model),
            "by_model": by_model,
        }

    async def all_users(self, days: int = 30) -> list[dict]:
        query = (
            select(User.id, User.email, User.name, User.role,
                   func.coalesce(func.sum(UsageRecord.prompt_tokens), 0),
                   func.coalesce(func.sum(UsageRecord.completion_tokens), 0),
                   func.count(UsageRecord.id))
            .outerjoin(UsageRecord, (UsageRecord.user_id == User.id) & self._window(days))
            .group_by(User.id)
            .order_by(func.coalesce(func.sum(UsageRecord.prompt_tokens + UsageRecord.completion_tokens), 0).desc())
        )
        rows = (await self.session.execute(query)).all()
        return [
            {"user_id": i, "email": e, "name": n, "role": r, "prompt_tokens": p, "completion_tokens": c, "calls": k}
            for i, e, n, r, p, c, k in rows
        ]
