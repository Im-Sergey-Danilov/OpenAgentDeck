"""
OpenProject connector: projects and work packages (search, read, create, comment) via API v3.
"""
import json

from app.services.agent.tool import Tool, schema
from app.services.connectors.base import Connector, Field
from app.services.connectors.http_helpers import call_json, dump


class OpenProjectConnector(Connector):
    kind = "openproject"
    title = "OpenProject"
    description = "Projects and work packages: search, read, create and comment."
    base_url_help = "OpenProject URL, e.g. https://openproject.example.com"
    credential_fields = [Field("api_key", "API key", secret=True, help="My account → Access tokens → API")]

    async def _call(self, method: str, path: str, **kwargs):
        return await call_json(method, f"{self.base_url}/api/v3{path}", label="OpenProject",
                               auth=("apikey", self.credentials.get("api_key", "")), **kwargs)

    @staticmethod
    def _package(w: dict) -> dict:
        links = w.get("_links", {})
        return {"id": w["id"], "subject": w["subject"], "type": links.get("type", {}).get("title"),
                "status": links.get("status", {}).get("title"), "assignee": links.get("assignee", {}).get("title"),
                "project": links.get("project", {}).get("title"), "due": w.get("dueDate")}

    async def verify(self) -> str:
        return (await self._call("GET", "/users/me"))["name"]

    async def projects(self, args: dict) -> str:
        data = await self._call("GET", "/projects", params={"pageSize": 100})
        return dump([{"id": p["id"], "identifier": p["identifier"], "name": p["name"]}
                     for p in data["_embedded"]["elements"]])

    async def search(self, args: dict) -> str:
        filters = [{"status": {"operator": "o", "values": []}}] if not args.get("include_closed") else []
        if args.get("query"):
            filters.append({"subjectOrId": {"operator": "**", "values": [args["query"]]}})
        if args.get("assigned_to_me"):
            filters.append({"assignee": {"operator": "=", "values": ["me"]}})
        path = f"/projects/{args['project']}/work_packages" if args.get("project") else "/work_packages"
        data = await self._call("GET", path, params={"filters": json.dumps(filters), "pageSize": 30})
        return dump([self._package(w) for w in data["_embedded"]["elements"]])

    async def get(self, args: dict) -> str:
        w = await self._call("GET", f"/work_packages/{int(args['id'])}")
        return dump({**self._package(w), "description": (w.get("description") or {}).get("raw")})

    async def create(self, args: dict) -> str:
        body = {"subject": args["subject"], "description": {"format": "markdown", "raw": args.get("description", "")}}
        w = await self._call("POST", f"/projects/{args['project']}/work_packages", json_body=body)
        return f"Created work package #{w['id']}."

    async def comment(self, args: dict) -> str:
        await self._call("POST", f"/work_packages/{int(args['id'])}/activities",
                         json_body={"comment": {"raw": args["comment"]}})
        return "Comment added."

    def tools(self) -> list[Tool]:
        return [
            self.tool("list_projects", "List projects.", schema({}), self.projects),
            self.tool("search_work_packages", "Search work packages (open by default).",
                      schema({"project": {"type": "string"}, "query": {"type": "string"},
                              "assigned_to_me": {"type": "boolean"}, "include_closed": {"type": "boolean"}}),
                      self.search),
            self.tool("get_work_package", "Read a work package.", schema({"id": {"type": "integer"}}, ["id"]), self.get),
            self.tool("create_work_package", "Create a work package in a project (id or identifier).",
                      schema({"project": {"type": "string"}, "subject": {"type": "string"},
                              "description": {"type": "string"}}, ["project", "subject"]), self.create, writes=True),
            self.tool("comment_work_package", "Comment on a work package.",
                      schema({"id": {"type": "integer"}, "comment": {"type": "string"}}, ["id", "comment"]),
                      self.comment, writes=True),
        ]
