"""
Custom API connector: turns an admin-described HTTP/JSON API (hand-written operations or an imported
OpenAPI spec) into agent tools, with no code. Used for in-house or proprietary systems.
"""
import json
import re
from urllib.parse import quote

import httpx

from app.services.agent.tool import Tool, schema
from app.services.connectors.base import Connector, ConnectorError, Field
from app.services.documents.reader import document_reader

AUTH_FIELDS: dict[str, list[Field]] = {
    "none": [],
    "bearer": [Field("token", "Access token", secret=True)],
    "header": [Field("api_key", "API key", secret=True)],
    "query": [Field("api_key", "API key", secret=True)],
    "basic": [Field("username", "Username"), Field("password", "Password", secret=True)],
}
JSON_TYPES = {"string", "integer", "number", "boolean", "object", "array"}
BODY_METHODS = {"POST", "PUT", "PATCH"}


class CustomApiConnector(Connector):
    kind = "custom_api"
    title = "Custom API"
    description = "Any HTTP/JSON API: import an OpenAPI spec or describe its endpoints. No code needed."
    base_url_help = "Base URL of the API, e.g. https://intranet.example.com/api"
    max_output = 30000

    @classmethod
    def fields_for(cls, options: dict) -> list[Field]:
        return AUTH_FIELDS.get((options or {}).get("auth_type", "none"), [])

    @classmethod
    def describe(cls) -> dict:
        return {**super().describe(), "custom": True, "auth_types": list(AUTH_FIELDS)}

    def _auth(self) -> tuple[dict, dict, tuple | None]:
        kind = self.options.get("auth_type", "none")
        headers = {str(k): str(v) for k, v in (self.options.get("headers") or {}).items()}
        params: dict = {}
        auth = None
        if kind == "bearer":
            headers["Authorization"] = f"Bearer {self.credentials.get('token', '')}"
        elif kind == "header":
            headers[self.options.get("auth_header") or "X-API-Key"] = self.credentials.get("api_key", "")
        elif kind == "query":
            params[self.options.get("auth_query") or "api_key"] = self.credentials.get("api_key", "")
        elif kind == "basic":
            auth = (self.credentials.get("username", ""), self.credentials.get("password", ""))
        return headers, params, auth

    async def _request(self, method: str, path: str, query: dict, body: dict | None) -> str:
        if not path.startswith("/") or "://" in path:
            raise ConnectorError("Invalid operation path")
        headers, auth_params, auth = self._auth()
        async with httpx.AsyncClient(timeout=float(self.options.get("timeout") or 30), follow_redirects=True) as client:
            response = await client.request(method, self.base_url + path, params={**query, **auth_params},
                                            json=body if body is not None else None, headers=headers, auth=auth)
        content_type = response.headers.get("content-type", "")
        if "json" in content_type:
            try:
                text = json.dumps(response.json(), ensure_ascii=False, indent=1)
            except ValueError:
                text = response.text
        elif "html" in content_type:
            text = document_reader._html(response.text)
        else:
            text = response.text
        if response.status_code >= 400:
            return f"HTTP {response.status_code}: {text[:2000]}"
        return text[: self.max_output] + ("\n...[truncated]" if len(text) > self.max_output else "")

    async def verify(self) -> str:
        path = self.options.get("verify_path") or "/"
        result = await self._request("GET", path if path.startswith("/") else "/" + path, {}, None)
        if result.startswith("HTTP 401") or result.startswith("HTTP 403"):
            raise ConnectorError(result[:200])
        return f"reachable ({result[:60]!r})"

    @staticmethod
    def safe_name(name: str, taken: set[str]) -> str:
        base = re.sub(r"[^a-zA-Z0-9_.-]+", "_", name.replace("[]", "")).strip("_.-")[:60] or "param"
        candidate, counter = base, 2
        while candidate in taken:
            candidate, counter = f"{base[:57]}_{counter}", counter + 1
        taken.add(candidate)
        return candidate

    def _param_names(self, operation: dict) -> dict[str, dict]:
        taken: set[str] = set()
        return {self.safe_name(p["name"], taken): p for p in operation.get("params") or [] if p.get("name")}

    def _tool_schema(self, operation: dict) -> dict:
        properties, required = {}, []
        for safe, param in self._param_names(operation).items():
            kind = param.get("type") if param.get("type") in JSON_TYPES else "string"
            description = param.get("description", "")
            if kind == "array" or param["name"].endswith("[]"):
                kind = "array"
                prop = {"type": "array", "items": {"type": "string"}, "description": description}
            else:
                prop = {"type": kind, "description": description}
            if param.get("enum") and kind != "array":
                prop["enum"] = param["enum"]
            properties[safe] = prop
            if param.get("required") or param.get("in") == "path":
                required.append(safe)
        return schema(properties, required)

    def _handler(self, operation: dict):
        method = (operation.get("method") or "GET").upper()

        names = self._param_names(operation)

        async def run(args: dict) -> str:
            path = operation.get("path") or "/"
            query, body = {}, {}
            for safe, param in names.items():
                name, where = param["name"], param.get("in", "query")
                value = args.get(safe, args.get(name))
                if value is None:
                    continue
                if where == "path":
                    text = str(value)
                    if text in (".", ".."):
                        raise ConnectorError("Invalid path value")
                    path = path.replace("{" + name + "}", quote(text, safe=""))
                elif where == "body":
                    if name == "body" and isinstance(value, dict):
                        body.update(value)
                    else:
                        body[name] = value
                elif isinstance(value, list):
                    query[name] = [str(v) for v in value]
                else:
                    query[name] = json.dumps(value) if isinstance(value, dict) else value
            if re.search(r"\{[^}]+\}", path):
                raise ConnectorError(f"Missing path parameters in {path}")
            return await self._request(method, path, query, body if method in BODY_METHODS else None)

        return run

    def tools(self) -> list[Tool]:
        tools = []
        for operation in self.options.get("operations") or []:
            if operation.get("enabled") is False or not operation.get("name"):
                continue
            name = re.sub(r"[^a-zA-Z0-9_]+", "_", operation["name"]).strip("_")[:36] or "call"
            method = (operation.get("method") or "GET").upper()
            writes = bool(operation.get("writes", method != "GET"))
            description = operation.get("description") or f"{method} {operation.get('path')}"
            tools.append(self.tool(name, description, self._tool_schema(operation), self._handler(operation), writes))
        return tools
