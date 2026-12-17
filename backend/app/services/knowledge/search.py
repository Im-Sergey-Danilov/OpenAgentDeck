"""
Finds the passages of knowledge bases that best match a question, by meaning when embeddings exist, else by words.
"""
from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import KnowledgeBase, KnowledgeChunk, KnowledgeFile
from app.services.memory.embedder import knowledge_embedder


class KnowledgeSearch:
    def __init__(self, session: AsyncSession):
        self.session = session

    def _base_query(self, base_ids: list[str]):
        return (select(KnowledgeChunk, KnowledgeFile.filename, KnowledgeBase.name)
                .join(KnowledgeFile, KnowledgeFile.id == KnowledgeChunk.knowledge_file_id)
                .join(KnowledgeBase, KnowledgeBase.id == KnowledgeChunk.base_id)
                .where(KnowledgeChunk.base_id.in_(base_ids)))

    async def _by_meaning(self, base_ids: list[str], query: str, limit: int) -> list:
        model = knowledge_embedder.model()
        vector = await knowledge_embedder.embed([query]) if model else None
        if not vector:
            return []
        statement = (self._base_query(base_ids)
                     .where(KnowledgeChunk.embedding_model == model, KnowledgeChunk.embedding.is_not(None))
                     .order_by(KnowledgeChunk.embedding.cosine_distance(vector[0])).limit(limit))
        return list((await self.session.execute(statement)).all())

    async def _by_words(self, base_ids: list[str], query: str, limit: int) -> list:
        document = func.to_tsvector("simple", KnowledgeChunk.text)
        tsquery = func.websearch_to_tsquery("simple", query)
        statement = (self._base_query(base_ids).where(document.op("@@")(tsquery))
                     .order_by(func.ts_rank(document, tsquery).desc()).limit(limit))
        rows = list((await self.session.execute(statement)).all())
        if rows:
            return rows
        words = [w for w in query.split() if len(w) > 2][:8]
        if not words:
            return []
        statement = (self._base_query(base_ids).where(or_(*[KnowledgeChunk.text.ilike(f"%{w}%") for w in words]))
                     .limit(limit))
        return list((await self.session.execute(statement)).all())

    async def search(self, base_ids: list[str], query: str, limit: int = 6) -> list[dict]:
        if not base_ids or not query.strip():
            return []
        rows = await self._by_meaning(base_ids, query, limit) or await self._by_words(base_ids, query, limit)
        return [{"base": base, "file": filename, "part": chunk.seq + 1, "text": chunk.text} for chunk, filename, base in rows]

    @staticmethod
    def render(hits: list[dict]) -> str:
        if not hits:
            return "Nothing relevant found in the knowledge bases."
        return "\n\n---\n\n".join(f"[{h['base']} / {h['file']}, part {h['part']}]\n{h['text']}" for h in hits)
