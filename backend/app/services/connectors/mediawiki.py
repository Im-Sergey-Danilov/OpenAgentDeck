"""
MediaWiki connector: search, read and edit wiki pages using the user's bot password.
"""
import re

import httpx

from app.services.agent.tool import Tool, schema
from app.services.connectors.base import Connector, ConnectorError, Field


class MediaWikiConnector(Connector):
    kind = "mediawiki"
    title = "MediaWiki"
    description = "Search, read and edit pages of a MediaWiki instance."
    base_url_help = "Full API endpoint, e.g. https://wiki.example.com/w/api.php"
    credential_fields = [
        Field("username", "Bot username", help="Special:BotPasswords, e.g. Alice@agent"),
        Field("password", "Bot password", secret=True),
    ]

    async def _session(self) -> httpx.AsyncClient:
        client = httpx.AsyncClient(timeout=30, follow_redirects=True)
        token = await self._get(client, action="query", meta="tokens", type="login")
        result = await self._post(client, action="login", lgname=self.credentials.get("username", ""),
                                  lgpassword=self.credentials.get("password", ""),
                                  lgtoken=token["query"]["tokens"]["logintoken"])
        if result.get("login", {}).get("result") != "Success":
            await client.aclose()
            raise ConnectorError(f"Wiki login failed: {result.get('login', {}).get('reason', 'unknown')}")
        return client

    async def _get(self, client: httpx.AsyncClient, **params) -> dict:
        response = await client.get(self.base_url, params={**params, "format": "json", "formatversion": "2"})
        response.raise_for_status()
        return response.json()

    async def _post(self, client: httpx.AsyncClient, **data) -> dict:
        response = await client.post(self.base_url, data={**data, "format": "json", "formatversion": "2"})
        response.raise_for_status()
        return response.json()

    async def verify(self) -> str:
        async with await self._session() as client:
            info = await self._get(client, action="query", meta="userinfo")
            return info["query"]["userinfo"]["name"]

    async def search(self, args: dict) -> str:
        async with await self._session() as client:
            data = await self._get(client, action="query", list="search", srsearch=args["query"],
                                   srlimit=min(int(args.get("limit", 10)), 50))
        hits = data.get("query", {}).get("search", [])
        if not hits:
            return "No pages found."
        return "\n".join(f"- {h['title']}: {re.sub('<[^>]+>', '', h.get('snippet', ''))}" for h in hits)

    async def read(self, args: dict) -> str:
        async with await self._session() as client:
            data = await self._get(client, action="query", prop="revisions", titles=args["title"],
                                   rvprop="content|timestamp|user", rvslots="main")
        pages = data.get("query", {}).get("pages", [])
        if not pages or pages[0].get("missing"):
            return f"Page '{args['title']}' does not exist."
        revision = pages[0]["revisions"][0]
        content = revision["slots"]["main"]["content"]
        return f"Last edited {revision['timestamp']} by {revision['user']}\n\n{content[:60000]}"

    async def edit(self, args: dict) -> str:
        async with await self._session() as client:
            csrf = (await self._get(client, action="query", meta="tokens"))["query"]["tokens"]["csrftoken"]
            result = await self._post(client, action="edit", title=args["title"], text=args["content"],
                                      summary=args.get("summary", "Edited via Agentic UI"), token=csrf)
        if "error" in result:
            raise ConnectorError(result["error"].get("info", "edit failed"))
        return f"Saved '{args['title']}' ({result.get('edit', {}).get('result', 'ok')})."

    def tools(self) -> list[Tool]:
        return [
            self.tool("search", "Full-text search of wiki pages.",
                      schema({"query": {"type": "string"}, "limit": {"type": "integer"}}, ["query"]), self.search),
            self.tool("read_page", "Read the wikitext of a page by its exact title.",
                      schema({"title": {"type": "string"}}, ["title"]), self.read),
            self.tool("edit_page", "Create or replace a page with new wikitext.",
                      schema({"title": {"type": "string"}, "content": {"type": "string"},
                              "summary": {"type": "string"}}, ["title", "content"]), self.edit, writes=True),
        ]
