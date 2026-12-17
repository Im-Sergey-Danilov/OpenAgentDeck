"""
Zulip chat connector: search and send messages, list streams, and feed received messages to memory.
"""
import json
from datetime import datetime, timezone

import httpx

from app.services.agent.tool import Tool, schema
from app.services.connectors.base import Connector, ConnectorError, Field
from app.services.documents.reader import document_reader
from app.services.memory.source import MemoryItem, MemorySource


class ZulipConnector(Connector, MemorySource):
    kind = "zulip"
    title = "Zulip"
    description = "Team chat: search and send messages, list streams. Feeds the memory engine."
    base_url_help = "Zulip server URL, e.g. https://chat.example.com"
    credential_fields = [
        Field("email", "Zulip email"),
        Field("api_key", "API key", secret=True, help="Personal settings → Account & privacy → API key"),
    ]

    async def _call(self, method: str, path: str, **kwargs) -> dict:
        auth = (self.credentials.get("email", ""), self.credentials.get("api_key", ""))
        async with httpx.AsyncClient(base_url=f"{self.base_url}/api/v1", auth=auth, timeout=30) as client:
            response = await client.request(method, path, **kwargs)
        data = response.json() if response.content else {}
        if response.status_code >= 400 or data.get("result") == "error":
            raise ConnectorError(f"Zulip: {data.get('msg', response.status_code)}")
        return data

    async def _messages(self, anchor: str, before: int, after: int, narrow: list) -> list[dict]:
        params = {"anchor": anchor, "num_before": before, "num_after": after, "narrow": json.dumps(narrow),
                  "apply_markdown": "false"}
        return (await self._call("GET", "/messages", params=params)).get("messages", [])

    @staticmethod
    def _where(message: dict) -> str:
        if message.get("type") == "stream":
            return f"#{message.get('display_recipient')} > {message.get('subject')}"
        return "direct message"

    async def verify(self) -> str:
        return (await self._call("GET", "/users/me")).get("full_name", "ok")

    async def fetch_memory(self, cursor: str) -> tuple[list[MemoryItem], str]:
        if cursor:
            messages = [m for m in await self._messages(cursor, 0, 1000, []) if str(m["id"]) != cursor]
        else:
            messages = await self._messages("newest", 500, 0, [])
        me = self.credentials.get("email", "").lower()
        items = [MemoryItem(
            kind="message", external_id=str(m["id"]),
            occurred_at=datetime.fromtimestamp(m["timestamp"], tz=timezone.utc),
            sender=f"{m.get('sender_full_name')} <{m.get('sender_email')}>",
            recipients=", ".join(r.get("email", "") for r in m["display_recipient"]) if isinstance(m.get("display_recipient"), list) else "",
            subject=m.get("subject", ""), body=m.get("content", "")[:8000], location=self._where(m),
            meta={"stream": m.get("display_recipient") if m.get("type") == "stream" else None},
        ) for m in messages if m.get("sender_email", "").lower() != me]
        new_cursor = str(messages[-1]["id"]) if messages else cursor
        return items, new_cursor

    async def search(self, args: dict) -> str:
        narrow = []
        if args.get("query"):
            narrow.append({"operator": "search", "operand": args["query"]})
        if args.get("stream"):
            narrow.append({"operator": "stream", "operand": args["stream"]})
        if args.get("sender"):
            narrow.append({"operator": "sender", "operand": args["sender"]})
        messages = await self._messages("newest", min(int(args.get("limit") or 20), 100), 0, narrow)
        return "\n\n".join(
            f"[{datetime.fromtimestamp(m['timestamp'], tz=timezone.utc):%Y-%m-%d %H:%M}] {m['sender_full_name']} "
            f"in {self._where(m)}:\n{document_reader._html(m['content'])[:1500]}" for m in messages[::-1]
        ) or "No messages."

    async def send(self, args: dict) -> str:
        if args.get("stream"):
            data = {"type": "stream", "to": args["stream"], "topic": args.get("topic") or "general", "content": args["content"]}
        else:
            data = {"type": "private", "to": json.dumps([e.strip() for e in args.get("to", "").split(",") if e.strip()]),
                    "content": args["content"]}
        result = await self._call("POST", "/messages", data=data)
        return f"Message {result.get('id')} sent."

    async def streams(self, args: dict) -> str:
        subs = (await self._call("GET", "/users/me/subscriptions")).get("subscriptions", [])
        return "\n".join(f"#{s['name']}: {s.get('description', '')}" for s in subs) or "No streams."

    def tools(self) -> list[Tool]:
        return [
            self.tool("search_messages", "Search messages by words, stream or sender email.",
                      schema({"query": {"type": "string"}, "stream": {"type": "string"}, "sender": {"type": "string"},
                              "limit": {"type": "integer"}}), self.search),
            self.tool("list_streams", "List the streams the user is subscribed to.", schema({}), self.streams),
            self.tool("send_message", "Send a message to a stream+topic or as a direct message to emails (comma separated).",
                      schema({"stream": {"type": "string"}, "topic": {"type": "string"}, "to": {"type": "string"},
                              "content": {"type": "string"}}, ["content"]), self.send, writes=True),
        ]
