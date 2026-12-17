"""
Kimai time-tracking connector, limited to the current month in the user's Kimai time zone: list projects,
activities and timesheets, and record, edit or delete this month's entries with the user's API token.
"""
import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

from app.services.agent.tool import Tool, schema
from app.services.connectors.base import Connector, ConnectorError, Field

KIMAI_FORMAT = "%Y-%m-%dT%H:%M:%S"


class KimaiConnector(Connector):
    kind = "kimai"
    title = "Kimai"
    description = "Time tracking for the current month: projects, activities, and reading, recording, editing and deleting timesheets."
    base_url_help = "Kimai root URL, e.g. https://kimai.example.com"
    credential_fields = [Field("api_token", "API token", secret=True, help="Avatar → Edit profile → API access")]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._zone: ZoneInfo | None = None

    async def _call(self, method: str, path: str, **kwargs):
        headers = {"Authorization": f"Bearer {self.credentials.get('api_token', '').strip()}"}
        async with httpx.AsyncClient(base_url=f"{self.base_url}/api", headers=headers, timeout=30) as client:
            response = await client.request(method, path, **kwargs)
        if response.status_code in (401, 403):
            raise ConnectorError("Kimai rejected the API token. In Kimai open your avatar → Edit profile → API access, "
                                 "create a new token and paste it again under Settings → Integrations.")
        if response.status_code >= 400:
            raise ConnectorError(f"Kimai {response.status_code}: {response.text[:300]}")
        return response.json() if response.content else {}

    async def _timezone(self) -> ZoneInfo:
        if self._zone is None:
            me = await self._call("GET", "/users/me")
            name = next((p.get("value") for p in me.get("preferences", []) if p.get("name") == "timezone"), None)
            try:
                self._zone = ZoneInfo(name or "UTC")
            except ZoneInfoNotFoundError:
                self._zone = ZoneInfo("UTC")
        return self._zone

    async def _month(self) -> tuple[datetime, datetime]:
        now = datetime.now(await self._timezone())
        start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        end = (start + timedelta(days=32)).replace(day=1) - timedelta(seconds=1)
        return start, end

    async def _parse(self, value: str) -> datetime:
        zone = await self._timezone()
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ConnectorError(f"Invalid date/time '{value}'; use YYYY-MM-DDTHH:MM:SS") from exc
        return parsed.astimezone(zone) if parsed.tzinfo else parsed.replace(tzinfo=zone)

    async def _require_this_month(self, value: str, what: str) -> datetime:
        moment = await self._parse(value)
        start, end = await self._month()
        if not start <= moment <= end:
            raise ConnectorError(f"{what} {moment:%Y-%m-%d %H:%M} is outside the current month "
                                 f"({start:%Y-%m-%d} to {end:%Y-%m-%d}); only this month's entries can be used.")
        return moment

    async def _entry_this_month(self, entry_id: int) -> dict:
        entry = await self._call("GET", f"/timesheets/{entry_id}")
        await self._require_this_month(entry["begin"], f"Timesheet {entry_id} starts")
        return entry

    async def verify(self) -> str:
        me = await self._call("GET", "/users/me")
        return me.get("username", "ok")

    @staticmethod
    def _dump(data) -> str:
        return json.dumps(data, ensure_ascii=False, indent=1)[:30000]

    async def projects(self, args: dict) -> str:
        items = await self._call("GET", "/projects", params={"visible": 1})
        return self._dump([{"id": p["id"], "name": p["name"], "customer": p.get("parentTitle")} for p in items])

    async def activities(self, args: dict) -> str:
        params = {"visible": 1}
        if args.get("project_id"):
            params["project"] = args["project_id"]
        items = await self._call("GET", "/activities", params=params)
        return self._dump([{"id": a["id"], "name": a["name"]} for a in items])

    async def timesheets(self, args: dict) -> str:
        start, end = await self._month()
        begin = max(await self._parse(args["begin"]), start) if args.get("begin") else start
        finish = min(await self._parse(args["end"]), end) if args.get("end") else end
        note = ""
        if (args.get("begin") and begin == start and (await self._parse(args["begin"])) < start) or \
                (args.get("end") and finish == end and (await self._parse(args["end"])) > end):
            note = f"Note: only the current month ({start:%Y-%m-%d} to {end:%Y-%m-%d}) is available.\n"
        if begin > finish:
            return note + "No timesheets: the requested period is outside the current month."
        params = {"size": min(int(args.get("limit") or 50), 200), "full": "true",
                  "begin": begin.strftime(KIMAI_FORMAT), "end": finish.strftime(KIMAI_FORMAT)}
        items = await self._call("GET", "/timesheets", params=params)
        return note + self._dump([
            {"id": t["id"], "begin": t["begin"], "end": t.get("end"), "duration_s": t.get("duration"),
             "project": (t.get("project") or {}).get("name"), "activity": (t.get("activity") or {}).get("name"),
             "description": t.get("description")}
            for t in items
        ])

    async def record(self, args: dict) -> str:
        begin = await self._require_this_month(args["begin"], "Start")
        body = {"begin": begin.strftime(KIMAI_FORMAT), "project": args["project"], "activity": args["activity"]}
        if args.get("end"):
            body["end"] = (await self._require_this_month(args["end"], "End")).strftime(KIMAI_FORMAT)
        if args.get("description"):
            body["description"] = args["description"]
        created = await self._call("POST", "/timesheets", json=body)
        return f"Timesheet {created.get('id')} created."

    async def update(self, args: dict) -> str:
        entry_id = int(args["id"])
        await self._entry_this_month(entry_id)
        body = {}
        for key in ("begin", "end"):
            if args.get(key):
                body[key] = (await self._require_this_month(args[key], key.capitalize())).strftime(KIMAI_FORMAT)
        for key in ("project", "activity", "description"):
            if args.get(key) is not None:
                body[key] = args[key]
        if not body:
            return "Nothing to change."
        await self._call("PATCH", f"/timesheets/{entry_id}", json=body)
        return f"Timesheet {entry_id} updated ({', '.join(body)})."

    async def delete(self, args: dict) -> str:
        entry_id = int(args["id"])
        entry = await self._entry_this_month(entry_id)
        await self._call("DELETE", f"/timesheets/{entry_id}")
        return f"Timesheet {entry_id} from {entry['begin'][:16]} deleted."

    async def stop(self, args: dict) -> str:
        await self._entry_this_month(int(args["id"]))
        await self._call("PATCH", f"/timesheets/{int(args['id'])}/stop")
        return f"Timesheet {args['id']} stopped."

    def tools(self) -> list[Tool]:
        when = {"type": "string", "description": "Local date/time YYYY-MM-DDTHH:MM:SS within the current month"}
        return [
            self.tool("list_projects", "List visible projects.", schema({}), self.projects),
            self.tool("list_activities", "List activities, optionally for one project.",
                      schema({"project_id": {"type": "integer"}}), self.activities),
            self.tool("list_timesheets", "List the user's timesheets of the current month (other months are not available).",
                      schema({"begin": when, "end": when, "limit": {"type": "integer"}}), self.timesheets),
            self.tool("record_time", "Create a timesheet entry in the current month. Omit end to start a running timer.",
                      schema({"begin": when, "end": when, "project": {"type": "integer"},
                              "activity": {"type": "integer"}, "description": {"type": "string"}},
                             ["begin", "project", "activity"]), self.record, writes=True),
            self.tool("edit_timesheet", "Change a timesheet entry of the current month: times, project, activity or description.",
                      schema({"id": {"type": "integer"}, "begin": when, "end": when, "project": {"type": "integer"},
                              "activity": {"type": "integer"}, "description": {"type": "string"}}, ["id"]),
                      self.update, writes=True),
            self.tool("delete_timesheet", "Delete a timesheet entry of the current month.",
                      schema({"id": {"type": "integer"}}, ["id"]), self.delete, writes=True),
            self.tool("stop_timer", "Stop a running timesheet of the current month by id.",
                      schema({"id": {"type": "integer"}}, ["id"]), self.stop, writes=True),
        ]
