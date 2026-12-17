"""
Redmine connector: projects, issues and time entries with the user's API key.
"""
from app.services.agent.tool import Tool, schema
from app.services.connectors.base import Connector, Field
from app.services.connectors.http_helpers import call_json, dump


class RedmineConnector(Connector):
    kind = "redmine"
    title = "Redmine"
    description = "Projects, issues (read, create, comment) and time logging."
    base_url_help = "Redmine URL, e.g. https://redmine.example.com"
    credential_fields = [Field("api_key", "API key", secret=True, help="My account → API access key")]

    async def _call(self, method: str, path: str, **kwargs):
        return await call_json(method, f"{self.base_url}{path}", label="Redmine",
                               headers={"X-Redmine-API-Key": self.credentials.get("api_key", "")}, **kwargs)

    async def verify(self) -> str:
        return (await self._call("GET", "/users/current.json"))["user"]["login"]

    async def projects(self, args: dict) -> str:
        data = await self._call("GET", "/projects.json", params={"limit": 100})
        return dump([{"id": p["id"], "identifier": p["identifier"], "name": p["name"]} for p in data["projects"]])

    async def issues(self, args: dict) -> str:
        params = {"limit": 30, "status_id": args.get("status", "open"), "sort": "updated_on:desc"}
        if args.get("project"):
            params["project_id"] = args["project"]
        if args.get("assigned_to_me"):
            params["assigned_to_id"] = "me"
        if args.get("query"):
            params["subject"] = f"~{args['query']}"
        data = await self._call("GET", "/issues.json", params=params)
        return dump([{"id": i["id"], "subject": i["subject"], "status": i["status"]["name"],
                      "project": i["project"]["name"], "assignee": (i.get("assigned_to") or {}).get("name")}
                     for i in data["issues"]])

    async def issue(self, args: dict) -> str:
        data = await self._call("GET", f"/issues/{int(args['id'])}.json", params={"include": "journals"})
        issue = data["issue"]
        notes = [{"by": j["user"]["name"], "on": j["created_on"], "notes": j.get("notes")}
                 for j in issue.get("journals", []) if j.get("notes")]
        return dump({"id": issue["id"], "subject": issue["subject"], "description": issue.get("description"),
                     "status": issue["status"]["name"], "notes": notes[-10:]})

    async def create_issue(self, args: dict) -> str:
        data = await self._call("POST", "/issues.json", json_body={"issue": {
            "project_id": args["project"], "subject": args["subject"], "description": args.get("description", "")}})
        return f"Created issue #{data['issue']['id']}."

    async def comment(self, args: dict) -> str:
        await self._call("PUT", f"/issues/{int(args['id'])}.json", json_body={"issue": {"notes": args["notes"]}})
        return "Comment added."

    async def log_time(self, args: dict) -> str:
        entry = {"issue_id": args.get("issue_id"), "project_id": args.get("project"), "hours": args["hours"],
                 "comments": args.get("comment", ""), "spent_on": args.get("date")}
        await self._call("POST", "/time_entries.json", json_body={"time_entry": {k: v for k, v in entry.items() if v}})
        return "Time logged."

    def tools(self) -> list[Tool]:
        return [
            self.tool("list_projects", "List projects.", schema({}), self.projects),
            self.tool("list_issues", "List issues. status: open, closed or *.",
                      schema({"project": {"type": "string"}, "status": {"type": "string"}, "query": {"type": "string"},
                              "assigned_to_me": {"type": "boolean"}}), self.issues),
            self.tool("get_issue", "Read an issue with recent comments.", schema({"id": {"type": "integer"}}, ["id"]),
                      self.issue),
            self.tool("create_issue", "Create an issue.", schema({"project": {"type": "string"},
                      "subject": {"type": "string"}, "description": {"type": "string"}}, ["project", "subject"]),
                      self.create_issue, writes=True),
            self.tool("add_comment", "Add a comment to an issue.",
                      schema({"id": {"type": "integer"}, "notes": {"type": "string"}}, ["id", "notes"]), self.comment,
                      writes=True),
            self.tool("log_time", "Log hours on an issue or project. date as YYYY-MM-DD.",
                      schema({"issue_id": {"type": "integer"}, "project": {"type": "string"}, "hours": {"type": "number"},
                              "comment": {"type": "string"}, "date": {"type": "string"}}, ["hours"]), self.log_time,
                      writes=True),
        ]
