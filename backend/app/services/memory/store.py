"""
Memory engine queries: stores events, searches them by text, meaning, sender, source and time, and prunes old ones.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import Text, cast, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import MemoryEvent
from app.models.base import new_id, utcnow
from app.services.memory.embedder import embedder
from app.services.memory.source import MemoryItem


class MemoryStore:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def add(self, user_id: str, source_id: str, source_name: str, items: list[MemoryItem]) -> int:
        if not items:
            return 0
        vectors = await embedder.embed([f"{i.subject}\n{i.sender}\n{i.body}" for i in items]) or [None] * len(items)
        rows = [{
            "id": new_id(), "user_id": user_id, "source_id": source_id, "source_name": source_name,
            "kind": i.kind, "external_id": i.external_id[:500], "occurred_at": i.occurred_at,
            "sender": i.sender[:500], "recipients": i.recipients, "subject": i.subject, "body": i.body[:20000],
            "location": i.location[:500], "meta": i.meta, "embedding": v, "created_at": utcnow(), "updated_at": utcnow(),
        } for i, v in zip(items, vectors)]
        statement = insert(MemoryEvent).values(rows).on_conflict_do_nothing(
            index_elements=["user_id", "source_id", "external_id"])
        result = await self.session.execute(statement)
        await self.session.commit()
        return result.rowcount or 0

    async def upsert(self, user_id: str, source_id: str, source_name: str, item: MemoryItem) -> None:
        vector = await embedder.embed([f"{item.subject}\n{item.body}"])
        values = {
            "id": new_id(), "user_id": user_id, "source_id": source_id, "source_name": source_name, "kind": item.kind,
            "external_id": item.external_id[:500], "occurred_at": item.occurred_at, "sender": item.sender[:500],
            "recipients": item.recipients, "subject": item.subject, "body": item.body[:20000],
            "location": item.location[:500], "meta": item.meta, "embedding": vector[0] if vector else None,
            "created_at": utcnow(), "updated_at": utcnow(),
        }
        changed = {k: values[k] for k in ("occurred_at", "subject", "body", "location", "meta", "embedding", "updated_at")}
        statement = insert(MemoryEvent).values(values).on_conflict_do_update(
            index_elements=["user_id", "source_id", "external_id"], set_=changed)
        await self.session.execute(statement)
        await self.session.commit()

    async def recent(self, user_id: str, kind: str, limit: int, exclude_external: str | None = None) -> list[MemoryEvent]:
        statement = select(MemoryEvent).where(MemoryEvent.user_id == user_id, MemoryEvent.kind == kind)
        if exclude_external:
            statement = statement.where(MemoryEvent.external_id != exclude_external)
        return list((await self.session.scalars(statement.order_by(MemoryEvent.occurred_at.desc()).limit(limit))).all())

    async def get_external(self, user_id: str, source_id: str, external_id: str) -> MemoryEvent | None:
        return await self.session.scalar(select(MemoryEvent).where(
            MemoryEvent.user_id == user_id, MemoryEvent.source_id == source_id, MemoryEvent.external_id == external_id))

    async def search(self, user_id: str, query: str | None = None, sender: str | None = None,
                     source: str | None = None, kind: str | None = None, since: datetime | None = None,
                     until: datetime | None = None, limit: int = 20) -> list[MemoryEvent]:
        statement = select(MemoryEvent).where(MemoryEvent.user_id == user_id)
        if sender:
            statement = statement.where(or_(MemoryEvent.sender.ilike(f"%{sender}%"),
                                            MemoryEvent.recipients.ilike(f"%{sender}%")))
        if source:
            statement = statement.where(MemoryEvent.source_name.ilike(f"%{source}%"))
        if kind:
            statement = statement.where(MemoryEvent.kind == kind)
        if since:
            statement = statement.where(MemoryEvent.occurred_at >= since)
        if until:
            statement = statement.where(MemoryEvent.occurred_at <= until)
        if query:
            vector = await embedder.embed([query])
            if vector:
                statement = statement.where(MemoryEvent.embedding.is_not(None)).order_by(
                    MemoryEvent.embedding.cosine_distance(vector[0]))
            else:
                document = func.to_tsvector("simple", MemoryEvent.subject + " " + MemoryEvent.sender + " "
                                            + MemoryEvent.body + " " + MemoryEvent.location)
                words = [w for w in query.split() if w]
                statement = statement.where(or_(
                    document.op("@@")(func.plainto_tsquery("simple", query)),
                    *[cast(MemoryEvent.subject, Text).ilike(f"%{w}%") for w in words],
                )).order_by(MemoryEvent.occurred_at.desc())
        else:
            statement = statement.order_by(MemoryEvent.occurred_at.desc())
        return list((await self.session.scalars(statement.limit(min(limit, 100)))).all())

    async def stats(self, user_id: str) -> list[dict]:
        statement = (select(MemoryEvent.source_name, MemoryEvent.kind, func.count(), func.max(MemoryEvent.occurred_at))
                     .where(MemoryEvent.user_id == user_id)
                     .group_by(MemoryEvent.source_name, MemoryEvent.kind))
        return [{"source": s, "kind": k, "count": c, "latest": l} for s, k, c, l in (await self.session.execute(statement)).all()]

    async def clear(self, user_id: str) -> None:
        await self.session.execute(delete(MemoryEvent).where(MemoryEvent.user_id == user_id))
        await self.session.commit()

    async def prune(self, retention_days: int) -> None:
        await self.session.execute(delete(MemoryEvent).where(
            MemoryEvent.occurred_at < utcnow() - timedelta(days=retention_days)))
        await self.session.commit()

    @staticmethod
    def render(events: list[MemoryEvent]) -> str:
        if not events:
            return "Nothing found in memory."
        lines = []
        for e in events:
            head = f"[{e.occurred_at:%Y-%m-%d %H:%M} UTC] {e.kind} via {e.source_name}"
            if e.location:
                head += f" ({e.location})"
            parts = [head, f"From: {e.sender}"]
            if e.recipients:
                parts.append(f"To: {e.recipients[:300]}")
            if e.subject:
                parts.append(f"Subject: {e.subject}")
            if e.body:
                parts.append(e.body[:800])
            lines.append("\n".join(parts))
        return "\n\n---\n\n".join(lines)
