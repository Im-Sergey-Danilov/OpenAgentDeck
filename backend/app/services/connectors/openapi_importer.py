"""
Reads an OpenAPI 3 or Swagger 2 document (URL or text) and converts its endpoints into Custom API operations.
"""
import json
import re

import httpx
import yaml

from app.services.errors import BadRequest

METHODS = ("get", "post", "put", "patch", "delete")


class OpenApiImporter:
    max_operations = 150

    async def load(self, url: str | None, text: str | None) -> dict:
        if url:
            async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
                response = await client.get(url)
            if response.status_code >= 400:
                raise BadRequest(f"Could not download the spec: HTTP {response.status_code}")
            text = response.text
        if not text:
            raise BadRequest("Provide a spec URL or paste the spec")
        try:
            spec = json.loads(text)
        except json.JSONDecodeError:
            try:
                spec = yaml.safe_load(text)
            except yaml.YAMLError as exc:
                raise BadRequest(f"The spec is neither JSON nor YAML: {exc}")
        if not isinstance(spec, dict) or "paths" not in spec:
            raise BadRequest("This does not look like an OpenAPI/Swagger document")
        return spec

    def _resolve(self, spec: dict, node, depth: int = 0):
        if not isinstance(node, dict) or depth > 6:
            return node or {}
        ref = node.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/"):
            target = spec
            for part in ref[2:].split("/"):
                target = target.get(part, {}) if isinstance(target, dict) else {}
            return self._resolve(spec, target, depth + 1)
        return node

    @staticmethod
    def _base_url(spec: dict) -> str:
        if spec.get("servers"):
            return str(spec["servers"][0].get("url", "")).rstrip("/")
        if spec.get("host"):
            scheme = (spec.get("schemes") or ["https"])[0]
            return f"{scheme}://{spec['host']}{spec.get('basePath', '')}".rstrip("/")
        return ""

    @staticmethod
    def _name(method: str, path: str, operation: dict) -> str:
        raw = operation.get("operationId") or f"{method}_{path}"
        name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", raw)
        return re.sub(r"[^a-zA-Z0-9]+", "_", name).strip("_").lower()[:36]

    def _param(self, spec: dict, raw: dict) -> dict | None:
        param = self._resolve(spec, raw)
        where = param.get("in")
        if where not in ("path", "query", "body"):
            return None
        schema = self._resolve(spec, param.get("schema") or param)
        return {"name": param.get("name"), "in": where, "type": schema.get("type", "string"),
                "description": (param.get("description") or "")[:300], "required": bool(param.get("required")),
                **({"enum": schema["enum"]} if schema.get("enum") else {})}

    def _body_params(self, spec: dict, operation: dict, params: list) -> list[dict]:
        body_param = next((p for p in params if p and p["in"] == "body"), None)
        content = (self._resolve(spec, operation.get("requestBody") or {}).get("content") or {})
        schema = self._resolve(spec, (content.get("application/json") or {}).get("schema") or {})
        if body_param:
            params.remove(body_param)
            raw = next((self._resolve(spec, p) for p in operation.get("parameters", []) if self._resolve(spec, p).get("in") == "body"), {})
            schema = self._resolve(spec, raw.get("schema") or {})
        if not schema:
            return []
        properties = schema.get("properties")
        if schema.get("type") == "object" and properties:
            required = set(schema.get("required") or [])
            result = []
            for name, prop in properties.items():
                prop = self._resolve(spec, prop)
                result.append({"name": name, "in": "body", "type": prop.get("type", "string"),
                               "description": (prop.get("description") or "")[:300], "required": name in required,
                               **({"enum": prop["enum"]} if prop.get("enum") else {})})
            return result
        return [{"name": "body", "in": "body", "type": "object", "description": "Request body (JSON)", "required": True}]

    def convert(self, spec: dict) -> dict:
        operations = []
        for path, item in (spec.get("paths") or {}).items():
            item = self._resolve(spec, item)
            shared = item.get("parameters") or []
            for method in METHODS:
                operation = item.get(method)
                if not isinstance(operation, dict):
                    continue
                params = [self._param(spec, p) for p in shared + (operation.get("parameters") or [])]
                params = [p for p in params if p and p.get("name")]
                params += self._body_params(spec, operation, params)
                summary = operation.get("summary") or ""
                details = operation.get("description") or ""
                operations.append({
                    "name": self._name(method, path, operation),
                    "description": (summary + (". " + details if details and details != summary else ""))[:600]
                    or f"{method.upper()} {path}",
                    "method": method.upper(), "path": path, "params": params,
                    "writes": method != "get", "enabled": method == "get",
                })
                if len(operations) >= self.max_operations:
                    break
        info = spec.get("info") or {}
        return {"title": info.get("title", ""), "description": (info.get("description") or "")[:1000],
                "base_url": self._base_url(spec), "operations": operations}


openapi_importer = OpenApiImporter()
