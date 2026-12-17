"""
Indexes knowledge files in the background: splits their text into chunks and stores them with embeddings.
"""
import asyncio
import logging

from sqlalchemy import delete, select

from app.core.database import database
from app.models import KnowledgeChunk, KnowledgeFile, StoredFile
from app.services.knowledge.chunker import Chunker
from app.services.memory.embedder import knowledge_embedder
from app.services.settings_service import settings_service

log = logging.getLogger(__name__)


class KnowledgeIndexer:
    batch = 32

    def __init__(self) -> None:
        self._tasks: set[asyncio.Task] = set()

    def schedule(self, knowledge_file_id: str) -> None:
        task = asyncio.create_task(self.index(knowledge_file_id))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _embed(self, texts: list[str]) -> tuple[list, str]:
        model = knowledge_embedder.model() or ""
        if not model:
            return [None] * len(texts), ""
        vectors: list = []
        for start in range(0, len(texts), self.batch):
            part = await knowledge_embedder.embed(texts[start:start + self.batch])
            if part is None:
                return [None] * len(texts), ""
            vectors += part
        return vectors, model

    async def index(self, knowledge_file_id: str) -> None:
        async with database.sessionmaker() as session:
            item = await session.get(KnowledgeFile, knowledge_file_id)
            stored = await session.get(StoredFile, item.file_id) if item else None
            if not item or not stored:
                return
            try:
                cfg = settings_service.section("knowledge")
                chunks = Chunker(int(cfg["chunk_chars"]), int(cfg["chunk_overlap"])).split(stored.text or "")
                if not chunks:
                    raise ValueError("No text could be read from this file")
                vectors, model = await self._embed(chunks)
                await session.execute(delete(KnowledgeChunk).where(KnowledgeChunk.knowledge_file_id == item.id))
                session.add_all([KnowledgeChunk(base_id=item.base_id, knowledge_file_id=item.id, seq=i, text=text,
                                                embedding_model=model, embedding=vector)
                                 for i, (text, vector) in enumerate(zip(chunks, vectors))])
                item.status, item.error, item.chunks = "ready", "", len(chunks)
            except Exception as exc:
                log.warning("indexing %s failed: %s", item.filename, exc)
                item.status, item.error = "error", str(exc)[:500]
            await session.commit()

    async def reindex_base(self, base_id: str) -> int:
        async with database.sessionmaker() as session:
            items = (await session.scalars(select(KnowledgeFile).where(KnowledgeFile.base_id == base_id))).all()
            for item in items:
                item.status = "indexing"
            await session.commit()
        for item in items:
            self.schedule(item.id)
        return len(items)


knowledge_indexer = KnowledgeIndexer()
