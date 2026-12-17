"""
Agent tool to search the knowledge bases the user may read.
"""
from app.core.database import database
from app.models import KnowledgeBase
from app.services.agent.tool import Tool, ToolContext, schema
from app.services.knowledge.search import KnowledgeSearch
from app.services.settings_service import settings_service


class KnowledgeSearchTool(Tool):
    name = "knowledge_search"
    parameters = schema({
        "query": {"type": "string", "description": "What to look for, as a question or key words"},
        "base": {"type": "string", "description": "Optional: name of one knowledge base to search"},
    }, ["query"])

    def __init__(self, bases: list[KnowledgeBase]):
        self.bases = bases
        self.description = (
            "Search the company knowledge bases for passages that answer a question. Use it before answering "
            "questions about internal documents, policies, products or procedures, and cite the file names you used."
        )

    async def run(self, args: dict, ctx: ToolContext) -> str:
        wanted = str(args.get("base") or "").strip().lower()
        bases = [b for b in self.bases if not wanted or wanted in b.name.lower()] or self.bases
        async with database.sessionmaker() as session:
            hits = await KnowledgeSearch(session).search([b.id for b in bases], str(args.get("query", "")),
                                                         int(settings_service.get("knowledge", "top_k")))
        return KnowledgeSearch.render(hits)
