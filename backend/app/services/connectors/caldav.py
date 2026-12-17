"""
CalDAV calendar connector (Nextcloud, Open-Xchange, SOGo, Radicale, ...): list and create events.
"""
import uuid
from datetime import datetime, timedelta, timezone
from xml.etree import ElementTree

import httpx

from app.services.agent.tool import Tool, schema
from app.services.connectors.base import Connector, ConnectorError, Field


class CalDavConnector(Connector):
    kind = "caldav"
    title = "Calendar (CalDAV)"
    description = "Read and create calendar events, e.g. Open-Xchange or Nextcloud calendars."
    base_url_help = "Calendar collection URL; may contain {username}, e.g. https://cloud.example.com/remote.php/dav/calendars/{username}/personal/"
    credential_fields = [Field("username", "Username"), Field("password", "Password or app password", secret=True)]

    @property
    def _auth(self) -> tuple:
        return self.credentials.get("username", ""), self.credentials.get("password", "")

    @property
    def _url(self) -> str:
        return self.base_url.replace("{username}", self._auth[0]).rstrip("/") + "/"

    @staticmethod
    def _stamp(value: datetime) -> str:
        return value.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    @staticmethod
    def _parse_time(value: str) -> str:
        value = value.split(":")[-1]
        try:
            if len(value) == 8:
                return datetime.strptime(value, "%Y%m%d").strftime("%Y-%m-%d (all day)")
            parsed = datetime.strptime(value.rstrip("Z"), "%Y%m%dT%H%M%S")
            return parsed.strftime("%Y-%m-%d %H:%M") + (" UTC" if value.endswith("Z") else "")
        except ValueError:
            return value

    def _events(self, ics: str) -> list[dict]:
        events, current = [], None
        lines = ics.replace("\r\n ", "").replace("\n ", "").splitlines()
        for line in lines:
            if line == "BEGIN:VEVENT":
                current = {}
            elif line == "END:VEVENT" and current is not None:
                events.append(current)
                current = None
            elif current is not None and ":" in line:
                key, _, value = line.partition(":")
                name = key.split(";")[0]
                if name in ("SUMMARY", "LOCATION", "DESCRIPTION", "ORGANIZER"):
                    current[name.lower()] = value.replace("\\n", "\n").replace("\\,", ",")
                elif name in ("DTSTART", "DTEND"):
                    current[name.lower()] = self._parse_time(key + ":" + value)
        return events

    async def _report(self, start: datetime, end: datetime) -> list[dict]:
        body = f'''<?xml version="1.0"?><c:calendar-query xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav">
<d:prop><c:calendar-data/></d:prop><c:filter><c:comp-filter name="VCALENDAR"><c:comp-filter name="VEVENT">
<c:time-range start="{self._stamp(start)}" end="{self._stamp(end)}"/></c:comp-filter></c:comp-filter></c:filter>
</c:calendar-query>'''
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.request("REPORT", self._url, auth=self._auth, content=body,
                                            headers={"Depth": "1", "Content-Type": "application/xml"})
        if response.status_code >= 400:
            raise ConnectorError(f"CalDAV {response.status_code}")
        events = []
        for node in ElementTree.fromstring(response.content).iter("{urn:ietf:params:xml:ns:caldav}calendar-data"):
            events += self._events(node.text or "")
        return sorted(events, key=lambda e: e.get("dtstart", ""))

    async def verify(self) -> str:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.request("PROPFIND", self._url, auth=self._auth, headers={"Depth": "0"})
        if response.status_code >= 400:
            raise ConnectorError(f"CalDAV {response.status_code}")
        return self._auth[0]

    async def list_events(self, args: dict) -> str:
        start = datetime.fromisoformat(args["start"]) if args.get("start") else datetime.now(timezone.utc)
        start = start if start.tzinfo else start.replace(tzinfo=timezone.utc)
        end = datetime.fromisoformat(args["end"]) if args.get("end") else start + timedelta(days=7)
        end = end if end.tzinfo else end.replace(tzinfo=timezone.utc)
        events = await self._report(start, end)
        return "\n".join(
            f"- {e.get('dtstart')} → {e.get('dtend', '')}: {e.get('summary', '(no title)')}"
            + (f" @ {e['location']}" if e.get("location") else "") for e in events
        ) or "No events in this period."

    async def create_event(self, args: dict) -> str:
        start = datetime.fromisoformat(args["start"])
        end = datetime.fromisoformat(args["end"]) if args.get("end") else start + timedelta(hours=1)
        start, end = (d if d.tzinfo else d.replace(tzinfo=timezone.utc) for d in (start, end))
        uid = uuid.uuid4().hex
        lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//AgenticUI//EN", "BEGIN:VEVENT", f"UID:{uid}",
                 f"DTSTAMP:{self._stamp(datetime.now(timezone.utc))}", f"DTSTART:{self._stamp(start)}",
                 f"DTEND:{self._stamp(end)}", f"SUMMARY:{args['title']}"]
        if args.get("location"):
            lines.append(f"LOCATION:{args['location']}")
        if args.get("description"):
            lines.append("DESCRIPTION:" + args["description"].replace("\n", "\\n"))
        lines += ["END:VEVENT", "END:VCALENDAR"]
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.put(self._url + f"{uid}.ics", auth=self._auth, content="\r\n".join(lines),
                                        headers={"Content-Type": "text/calendar; charset=utf-8"})
        if response.status_code >= 400:
            raise ConnectorError(f"CalDAV {response.status_code}")
        return f"Event '{args['title']}' created."

    def tools(self) -> list[Tool]:
        return [
            self.tool("list_events", "List events between two ISO datetimes (default: next 7 days).",
                      schema({"start": {"type": "string"}, "end": {"type": "string"}}), self.list_events),
            self.tool("create_event", "Create an event. Times as ISO datetimes with timezone offset.",
                      schema({"title": {"type": "string"}, "start": {"type": "string"}, "end": {"type": "string"},
                              "location": {"type": "string"}, "description": {"type": "string"}},
                             ["title", "start"]), self.create_event, writes=True),
        ]
