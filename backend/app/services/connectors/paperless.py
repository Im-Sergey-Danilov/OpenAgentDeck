"""
Paperless-ngx connector: full-text search over scanned documents and reading their OCR text.
"""
from app.services.agent.tool import Tool, schema
from app.services.connectors.base import Connector, Field
from app.services.connectors.http_helpers import call_json, dump


class PaperlessConnector(Connector):
    kind = "paperless"
    title = "Paperless-ngx"
    description = "Search archived documents (invoices, contracts, letters) and read their text."
    base_url_help = "Paperless URL, e.g. https://paperless.example.com"
    credential_fields = [Field("token", "API token", secret=True, help="Profile → API auth token")]

    async def _call(self, path: str, **kwargs):
        return await call_json("GET", f"{self.base_url}/api{path}", label="Paperless",
                               headers={"Authorization": f"Token {self.credentials.get('token', '')}"}, **kwargs)

    async def verify(self) -> str:
        await self._call("/documents/", params={"page_size": 1})
        return "ok"

    async def search(self, args: dict) -> str:
        params = {"query": args["query"], "page_size": 20}
        data = await self._call("/documents/", params=params)
        return dump([{"id": d["id"], "title": d["title"], "created": d.get("created"),
                      "correspondent": d.get("correspondent"), "snippet": (d.get("__search_hit__") or {}).get("highlights", "")[:300]}
                     for d in data.get("results", [])])

    async def read(self, args: dict) -> str:
        d = await self._call(f"/documents/{int(args['id'])}/")
        return f"{d['title']} (created {d.get('created')})\n\n{(d.get('content') or '')[:40000]}"

    def tools(self) -> list[Tool]:
        return [
            self.tool("search_documents", "Full-text search over archived documents.",
                      schema({"query": {"type": "string"}}, ["query"]), self.search),
            self.tool("read_document", "Read the OCR text of a document.", schema({"id": {"type": "integer"}}, ["id"]),
                      self.read),
        ]
