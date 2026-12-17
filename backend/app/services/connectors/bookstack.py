"""
BookStack documentation connector: search, read pages and create pages with the user's API token.
"""
from app.services.agent.tool import Tool, schema
from app.services.connectors.base import Connector, Field
from app.services.connectors.http_helpers import call_json, dump


class BookStackConnector(Connector):
    kind = "bookstack"
    title = "BookStack"
    description = "Search and read documentation pages, create new pages."
    base_url_help = "BookStack URL, e.g. https://docs.example.com"
    credential_fields = [Field("token_id", "Token ID"), Field("token_secret", "Token secret", secret=True)]

    async def _call(self, method: str, path: str, **kwargs):
        token = f"Token {self.credentials.get('token_id', '')}:{self.credentials.get('token_secret', '')}"
        return await call_json(method, f"{self.base_url}/api{path}", headers={"Authorization": token},
                               label="BookStack", **kwargs)

    async def verify(self) -> str:
        await self._call("GET", "/books", params={"count": 1})
        return "ok"

    async def search(self, args: dict) -> str:
        data = await self._call("GET", "/search", params={"query": args["query"], "count": 20})
        return dump([{"type": r["type"], "id": r["id"], "name": r["name"],
                      "preview": (r.get("preview_html") or {}).get("content", "")[:200]} for r in data["data"]])

    async def read(self, args: dict) -> str:
        return str(await self._call("GET", f"/pages/{int(args['id'])}/export/plaintext"))[:40000]

    async def books(self, args: dict) -> str:
        data = await self._call("GET", "/books", params={"count": 100})
        return dump([{"id": b["id"], "name": b["name"]} for b in data["data"]])

    async def create(self, args: dict) -> str:
        page = await self._call("POST", "/pages", json_body={"book_id": int(args["book_id"]), "name": args["name"],
                                                              "markdown": args["markdown"]})
        return f"Created page {page['id']} '{page['name']}'."

    def tools(self) -> list[Tool]:
        return [
            self.tool("search", "Full-text search across books, chapters and pages.",
                      schema({"query": {"type": "string"}}, ["query"]), self.search),
            self.tool("read_page", "Read a page as plain text.", schema({"id": {"type": "integer"}}, ["id"]), self.read),
            self.tool("list_books", "List books.", schema({}), self.books),
            self.tool("create_page", "Create a page (markdown) in a book.",
                      schema({"book_id": {"type": "integer"}, "name": {"type": "string"},
                              "markdown": {"type": "string"}}, ["book_id", "name", "markdown"]), self.create, writes=True),
        ]
