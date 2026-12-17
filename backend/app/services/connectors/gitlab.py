"""
GitLab connector: projects, issues and merge requests with the user's personal access token.
"""
from urllib.parse import quote

from app.services.agent.tool import Tool, schema
from app.services.connectors.base import Connector, Field
from app.services.connectors.http_helpers import call_json, dump


class GitLabConnector(Connector):
    kind = "gitlab"
    title = "GitLab"
    description = "Search projects, read and create issues, list merge requests."
    base_url_help = "GitLab URL, e.g. https://gitlab.example.com"
    credential_fields = [Field("token", "Personal access token", secret=True, help="Scopes: api or read_api")]

    async def _call(self, method: str, path: str, **kwargs):
        return await call_json(method, f"{self.base_url}/api/v4{path}", label="GitLab",
                               headers={"PRIVATE-TOKEN": self.credentials.get("token", "")}, **kwargs)

    @staticmethod
    def _project(value) -> str:
        return quote(str(value), safe="")

    async def verify(self) -> str:
        return (await self._call("GET", "/user"))["username"]

    async def projects(self, args: dict) -> str:
        items = await self._call("GET", "/projects", params={"search": args.get("query", ""), "membership": "true",
                                                             "per_page": 20, "order_by": "last_activity_at"})
        return dump([{"id": p["id"], "path": p["path_with_namespace"], "description": p.get("description")} for p in items])

    async def issues(self, args: dict) -> str:
        params = {"state": args.get("state", "opened"), "per_page": 30, "scope": "all"}
        if args.get("query"):
            params["search"] = args["query"]
        path = f"/projects/{self._project(args['project'])}/issues" if args.get("project") else "/issues"
        items = await self._call("GET", path, params=params)
        return dump([{"project_id": i["project_id"], "iid": i["iid"], "title": i["title"], "state": i["state"],
                      "assignees": [a["username"] for a in i.get("assignees", [])], "url": i["web_url"]} for i in items])

    async def issue(self, args: dict) -> str:
        item = await self._call("GET", f"/projects/{self._project(args['project'])}/issues/{int(args['iid'])}")
        return dump({k: item.get(k) for k in ("iid", "title", "state", "description", "labels", "web_url", "created_at")})

    async def create_issue(self, args: dict) -> str:
        item = await self._call("POST", f"/projects/{self._project(args['project'])}/issues",
                                json_body={"title": args["title"], "description": args.get("description", ""),
                                           "labels": args.get("labels", "")})
        return f"Created issue #{item['iid']}: {item['web_url']}"

    async def merge_requests(self, args: dict) -> str:
        path = f"/projects/{self._project(args['project'])}/merge_requests" if args.get("project") else "/merge_requests"
        items = await self._call("GET", path, params={"state": args.get("state", "opened"), "per_page": 30, "scope": "all"})
        return dump([{"iid": m["iid"], "title": m["title"], "author": m["author"]["username"], "url": m["web_url"]}
                     for m in items])

    def tools(self) -> list[Tool]:
        project = {"type": "string", "description": "Project id or path like group/name"}
        return [
            self.tool("search_projects", "Find projects the user is a member of.", schema({"query": {"type": "string"}}),
                      self.projects),
            self.tool("list_issues", "List issues, optionally in one project.",
                      schema({"project": project, "query": {"type": "string"},
                              "state": {"type": "string", "enum": ["opened", "closed", "all"]}}), self.issues),
            self.tool("get_issue", "Read one issue.", schema({"project": project, "iid": {"type": "integer"}},
                                                             ["project", "iid"]), self.issue),
            self.tool("create_issue", "Create an issue.",
                      schema({"project": project, "title": {"type": "string"}, "description": {"type": "string"},
                              "labels": {"type": "string"}}, ["project", "title"]), self.create_issue, writes=True),
            self.tool("list_merge_requests", "List merge requests.",
                      schema({"project": project, "state": {"type": "string"}}), self.merge_requests),
        ]
