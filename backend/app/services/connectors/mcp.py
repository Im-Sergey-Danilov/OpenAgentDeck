"""
Integration with any remote MCP server (Streamable HTTP): its tools become agent tools, with approvals for actions
that change data and optional per-user tokens.
"""
from __future__ import annotations

import re

from app.services.agent.tool import FunctionTool, Tool
from app.services.connectors.base import Connector, ConnectorError, Field
from app.services.mcp.client import McpError, mcp_pool

SKIP_SCHEMA_KEYS = ("$schema", "$id")


class McpConnector(Connector):
    kind = "mcp"
    title = "MCP server"
    description = "Any server that speaks the Model Context Protocol over HTTP. Its tools are offered to the assistant."
    base_url_help = "Full MCP endpoint, e.g. https://mcp.example.com/mcp"
    option_fields = [
        Field("auth", "Authentication: token or none", required=False, default="token"),
        Field("auth_header", "Header for the token", required=False, default="Authorization"),
        Field("auth_prefix", "Token prefix", required=False, default="Bearer",
              help="Leave empty to send the token as is"),
        Field("approval", "Ask for approval: writes, all or none", required=False, default="writes",
              help="writes = every tool not marked read-only by the server"),
        Field("allowed_tools", "Only these tools (comma separated, empty = all)", required=False),
    ]
    credential_fields = [Field("token", "Access token", secret=True, help="The token or API key for this MCP server")]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._listed: list[dict] = []

    @classmethod
    def fields_for(cls, options: dict) -> list[Field]:
        return [] if str((options or {}).get("auth", "token")).strip().lower() == "none" else cls.credential_fields

    def _headers(self) -> dict:
        token = str(self.credentials.get("token") or "").strip()
        if not token:
            return {}
        header = str(self.options.get("auth_header") or "Authorization").strip()
        prefix = str(self.options.get("auth_prefix", "Bearer") or "").strip()
        return {header: f"{prefix} {token}" if prefix else token}

    def _allowed(self, name: str) -> bool:
        allowed = {n.strip() for n in str(self.options.get("allowed_tools") or "").split(",") if n.strip()}
        return not allowed or name in allowed

    def _needs_approval(self, tool: dict) -> bool:
        mode = str(self.options.get("approval") or "writes").strip().lower()
        if mode in ("all", "none"):
            return mode == "all"
        return not (tool.get("annotations") or {}).get("readOnlyHint", False)

    @staticmethod
    def _schema(tool: dict) -> dict:
        schema = {k: v for k, v in (tool.get("inputSchema") or {}).items() if k not in SKIP_SCHEMA_KEYS}
        schema.setdefault("type", "object")
        schema.setdefault("properties", {})
        return schema

    async def prepare(self) -> None:
        try:
            self._listed = [t for t in await mcp_pool.tools(self.base_url, self._headers()) if self._allowed(t["name"])]
        except McpError as exc:
            raise ConnectorError(str(exc)) from exc

    def _make(self, spec: dict) -> Tool:
        client = mcp_pool.client(self.base_url, self._headers())
        remote = spec["name"]

        async def handler(args: dict) -> str:
            try:
                return await client.call_tool(remote, args)
            except McpError as exc:
                return f"Error: {exc}"

        local = re.sub(r"[^a-zA-Z0-9_-]+", "_", remote)
        title = (spec.get("annotations") or {}).get("title") or spec.get("title") or ""
        about = (spec.get("description") or title or remote).strip()[:1000]
        return FunctionTool(name=f"{self.tool_prefix}__{local}"[:64], description=f"[{self.instance_name}] {about}",
                            parameters=self._schema(spec), handler=handler,
                            requires_approval=self._needs_approval(spec), source=self.instance_name)

    def tools(self) -> list[Tool]:
        return [self._make(spec) for spec in self._listed]

    async def verify(self) -> str:
        try:
            client = mcp_pool.client(self.base_url, self._headers())
            await client.initialize()
            tools = await mcp_pool.tools(self.base_url, self._headers(), refresh=True)
        except McpError as exc:
            raise ConnectorError(str(exc)) from exc
        usable = [t["name"] for t in tools if self._allowed(t["name"])]
        return f"{client.server_info.get('name') or 'MCP server'}: {', '.join(usable[:12])}{'…' if len(usable) > 12 else ''}"
