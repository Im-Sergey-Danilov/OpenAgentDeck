"""
Optional text embeddings with an admin-selected model, for the memory engine and knowledge bases.
"""
import logging

from app.services.llm.model_catalog import model_catalog
from app.services.settings_service import settings_service

log = logging.getLogger(__name__)


class Embedder:
    max_chars = 4000

    def __init__(self, *settings: tuple[str, str]):
        self.settings = settings or (("memory", "embedding_model"),)

    def model(self) -> str | None:
        for section, key in self.settings:
            if value := settings_service.get(section, key):
                return value
        return None

    async def embed(self, texts: list[str]) -> list[list[float]] | None:
        model = self.model()
        client = await model_catalog.client_for(model) if model else None
        if not client or not texts:
            return None
        try:
            return await client.embeddings(model, [t[: self.max_chars] for t in texts])
        except Exception as exc:
            log.warning("embedding failed: %s", exc)
            return None


embedder = Embedder()
knowledge_embedder = Embedder(("knowledge", "embedding_model"), ("memory", "embedding_model"))
