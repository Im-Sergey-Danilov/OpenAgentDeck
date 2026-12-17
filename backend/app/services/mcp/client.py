"""
Minimal Model Context Protocol client over the Streamable HTTP transport: session start, tool listing and tool calls,
answering with plain JSON or a server-sent event stream.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import time

import httpx

PROTOCOL_VERSION = "2025-06-18"
CLIENT_INFO = {"name": "agentic-ui", "version": "1.0"}


class McpError(RuntimeError):
    pass


class McpClient:
    def __init__(self, url: str, headers: dict | None = None, timeout: float = 60):
        self.url = url
        self.headers = headers or {}
        self.timeout = timeout
        self.session_id: str | None = None
        self.protocol = PROTOCOL_VERSION
        self.server_info: dict = {}
        self._ids = itertools.count(1)

    def _headers(self) -> dict:
        headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json", **self.headers}
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
            headers["MCP-Protocol-Version"] = self.protocol
        return headers

    @staticmethod
    def _from_sse(text: str, request_id: int) -> dict | None:
        for block in text.split("\n\n"):
            data = "\n".join(line[5:].lstrip() for line in block.splitlines() if line.startswith("data:"))
            if not data:
                continue
            try:
                message = json.loads(data)
            except ValueError:
                continue
            if isinstance(message, dict) and message.get("id") == request_id:
                return message
        return None

    async def _post(self, payload: dict) -> httpx.Response:
        async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
            response = await client.post(self.url, headers=self._headers(), json=payload)
        if response.status_code in (401, 403):
            raise McpError(f"The MCP server rejected the credentials ({response.status_code})")
        if response.status_code == 404 and self.session_id:
            self.session_id = None
            raise McpError("session expired")
        if response.status_code >= 400:
            raise McpError(f"MCP server error {response.status_code}: {response.text[:300]}")
        return response

    async def request(self, method: str, params: dict | None = None) -> dict:
        if method != "initialize" and not self.session_id and not self.server_info:
            await self.initialize()
        request_id = next(self._ids)
        payload = {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params or {}}
        try:
            response = await self._post(payload)
        except McpError as exc:
            if str(exc) != "session expired":
                raise
            await self.initialize()
            response = await self._post(payload)
        if "text/event-stream" in response.headers.get("content-type", ""):
            message = self._from_sse(response.text, request_id)
        else:
            message = response.json() if response.content else None
        if not message:
            raise McpError("The MCP server sent no answer")
        if message.get("error"):
            raise McpError(message["error"].get("message") or str(message["error"]))
        return message.get("result") or {}

    async def initialize(self) -> dict:
        self.session_id = None
        self.server_info = {}
        request_id = next(self._ids)
        response = await self._post({"jsonrpc": "2.0", "id": request_id, "method": "initialize", "params": {
            "protocolVersion": PROTOCOL_VERSION, "capabilities": {}, "clientInfo": CLIENT_INFO}})
        self.session_id = response.headers.get("mcp-session-id")
        if "text/event-stream" in response.headers.get("content-type", ""):
            message = self._from_sse(response.text, request_id) or {}
        else:
            message = response.json()
        if message.get("error"):
            raise McpError(message["error"].get("message") or "initialize failed")
        result = message.get("result") or {}
        self.protocol = result.get("protocolVersion") or PROTOCOL_VERSION
        self.server_info = result.get("serverInfo") or {"name": "MCP server"}
        await self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return result

    async def list_tools(self) -> list[dict]:
        tools, cursor = [], None
        for _ in range(20):
            result = await self.request("tools/list", {"cursor": cursor} if cursor else {})
            tools += result.get("tools") or []
            cursor = result.get("nextCursor")
            if not cursor:
                break
        return tools

    async def call_tool(self, name: str, arguments: dict) -> str:
        result = await self.request("tools/call", {"name": name, "arguments": arguments})
        parts = []
        for item in result.get("content") or []:
            kind = item.get("type")
            if kind == "text":
                parts.append(item.get("text", ""))
            elif kind == "resource":
                resource = item.get("resource") or {}
                parts.append(resource.get("text") or f"[resource {resource.get('uri', '')}]")
            elif kind == "resource_link":
                parts.append(f"[{item.get('name') or 'link'}: {item.get('uri', '')}]")
            else:
                parts.append(f"[{kind} content]")
        if not parts and result.get("structuredContent") is not None:
            parts.append(json.dumps(result["structuredContent"], ensure_ascii=False))
        text = "\n".join(parts) or "(no output)"
        return f"Error from tool: {text}" if result.get("isError") else text


class McpPool:
    """Reuses one client and its tool list per server address and credential for a few minutes."""

    ttl = 300

    def __init__(self) -> None:
        self._clients: dict[str, McpClient] = {}
        self._tools: dict[str, tuple[float, list[dict]]] = {}

    @staticmethod
    def key(url: str, headers: dict) -> str:
        return hashlib.sha256((url + json.dumps(headers, sort_keys=True)).encode()).hexdigest()

    def client(self, url: str, headers: dict) -> McpClient:
        key = self.key(url, headers)
        if key not in self._clients:
            self._clients[key] = McpClient(url, headers)
        return self._clients[key]

    async def tools(self, url: str, headers: dict, refresh: bool = False) -> list[dict]:
        key = self.key(url, headers)
        cached = self._tools.get(key)
        if cached and not refresh and cached[0] > time.monotonic():
            return cached[1]
        tools = await self.client(url, headers).list_tools()
        self._tools[key] = (time.monotonic() + self.ttl, tools)
        return tools


mcp_pool = McpPool()
