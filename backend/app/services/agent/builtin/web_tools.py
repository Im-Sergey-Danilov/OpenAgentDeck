"""
Agent tools for web search (provider chosen by admins) and reading web pages.
"""
from app.services.agent.tool import Tool, ToolContext, schema
from app.services.search.page_fetcher import page_fetcher
from app.services.search.providers import PROVIDERS
from app.services.settings_service import settings_service


class WebSearchTool(Tool):
    name = "web_search"
    description = "Search the web. Returns titles, URLs and snippets; use fetch_url to read a result."
    parameters = schema({"query": {"type": "string"}}, ["query"])

    @staticmethod
    def configured() -> bool:
        return settings_service.get("search", "provider") in PROVIDERS

    async def run(self, args: dict, ctx: ToolContext) -> str:
        cfg = settings_service.section("search")
        provider = PROVIDERS[cfg["provider"]](cfg["base_url"], cfg["api_key"])
        hits = await provider.search(args["query"], int(cfg["result_count"]))
        if not hits:
            return "No results."
        return "\n\n".join(f"[{i + 1}] {h.title}\n{h.url}\n{h.snippet}" for i, h in enumerate(hits))


class FetchUrlTool(Tool):
    name = "fetch_url"
    description = "Read the text of a web page or online document (HTML, PDF, office files)."
    parameters = schema({"url": {"type": "string"}}, ["url"])

    async def run(self, args: dict, ctx: ToolContext) -> str:
        return await page_fetcher.fetch(args["url"], bool(settings_service.get("search", "allow_private_fetch")))
