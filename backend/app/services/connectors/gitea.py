"""
Gitea / Forgejo connector: repositories, issues and file contents with the user's access token.
"""
import base64

from app.services.agent.tool import Tool, schema
from app.services.connectors.base import Connector, Field
from app.services.connectors.http_helpers import call_json, dump


class GiteaConnector(Connector):
    kind = "gitea"
    title = "Gitea / Forgejo"
    description = "Search repositories, read files, list and create issues."
    base_url_help = "Gitea URL, e.g. https://git.example.com"
    credential_fields = [Field("token", "Access token", secret=True, help="Settings → Applications")]

    async def _call(self, method: str, path: str, **kwargs):
        return await call_json(method, f"{self.base_url}/api/v1{path}", label="Gitea",
                               headers={"Authorization": f"token {self.credentials.get('token', '')}"}, **kwargs)

    async def verify(self) -> str:
        return (await self._call("GET", "/user"))["login"]

    async def repos(self, args: dict) -> str:
        data = await self._call("GET", "/repos/search", params={"q": args.get("query", ""), "limit": 20})
        return dump([{"repo": r["full_name"], "description": r.get("description")} for r in data.get("data", [])])

    async def issues(self, args: dict) -> str:
        items = await self._call("GET", f"/repos/{args['repo']}/issues",
                                 params={"state": args.get("state", "open"), "type": "issues", "limit": 30,
                                         "q": args.get("query", "")})
        return dump([{"number": i["number"], "title": i["title"], "state": i["state"], "url": i["html_url"]} for i in items])

    async def create_issue(self, args: dict) -> str:
        item = await self._call("POST", f"/repos/{args['repo']}/issues",
                                json_body={"title": args["title"], "body": args.get("body", "")})
        return f"Created issue #{item['number']}: {item['html_url']}"

    async def read_file(self, args: dict) -> str:
        params = {"ref": args["ref"]} if args.get("ref") else {}
        data = await self._call("GET", f"/repos/{args['repo']}/contents/{args['path'].lstrip('/')}", params=params)
        if isinstance(data, list):
            return "\n".join(f"{'📁' if e['type'] == 'dir' else '📄'} {e['path']}" for e in data)
        return base64.b64decode(data.get("content") or "").decode(errors="replace")[:40000]

    def tools(self) -> list[Tool]:
        repo = {"type": "string", "description": "owner/name"}
        return [
            self.tool("search_repos", "Search repositories.", schema({"query": {"type": "string"}}), self.repos),
            self.tool("list_issues", "List issues of a repository.",
                      schema({"repo": repo, "state": {"type": "string", "enum": ["open", "closed", "all"]},
                              "query": {"type": "string"}}, ["repo"]), self.issues),
            self.tool("read_file", "Read a file or list a directory in a repository.",
                      schema({"repo": repo, "path": {"type": "string"}, "ref": {"type": "string"}}, ["repo", "path"]),
                      self.read_file),
            self.tool("create_issue", "Create an issue.", schema({"repo": repo, "title": {"type": "string"},
                                                                  "body": {"type": "string"}}, ["repo", "title"]),
                      self.create_issue, writes=True),
        ]
