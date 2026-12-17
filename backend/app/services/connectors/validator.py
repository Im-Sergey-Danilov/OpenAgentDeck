"""
Checks an integration before it is saved: lints the endpoint list (fixing what is safe to fix), sends the tools
to a model to make sure it accepts them, tests the connection, and smoke-tests read endpoints that need no input.
"""
import re
from dataclasses import asdict, dataclass

import httpx

from app.core.vault import vault
from app.models import ConnectorInstance, User
from app.services.connectors.base import Connector
from app.services.connectors.custom_api import CustomApiConnector
from app.services.connectors.registry import connector_registry
from app.services.errors import BadRequest
from app.services.llm.model_catalog import model_catalog
from app.services.llm.model_policy import model_policy

WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
MAX_TOOLS = 20
SMOKE_LIMIT = 10


@dataclass
class Issue:
    level: str
    message: str
    operation: str | None = None


class IntegrationValidator:
    def lint(self, kind: str, name: str, base_url: str, options: dict, others: list[ConnectorInstance]) -> list[Issue]:
        issues: list[Issue] = []
        if not base_url.startswith(("http://", "https://")):
            issues.append(Issue("error", "The URL must start with http:// or https://"))
        host = httpx.URL(base_url).host if base_url.startswith("http") else ""
        for other in others:
            if other.kind == kind and other.base_url.startswith("http") and httpx.URL(other.base_url).host == host:
                issues.append(Issue("warning", f"“{other.name}” already connects to the same server; the assistant may "
                                               "pick either. Consider disabling one."))
            elif host and other.base_url.startswith("http") and httpx.URL(other.base_url).host == host:
                issues.append(Issue("warning", f"“{other.name}” ({other.kind}) already connects to this server; overlapping "
                                               "tools make the assistant's choice harder."))
        if kind != "custom_api":
            return issues
        seen: set[str] = set()
        enabled = 0
        for op in options.get("operations") or []:
            label = f"{op.get('method', 'GET')} {op.get('path', '')}"
            method = (op.get("method") or "GET").upper()
            if method in WRITE_METHODS and not op.get("writes"):
                op["writes"] = True
                issues.append(Issue("fixed", "Changes data, so it now asks for approval", label))
            name = re.sub(r"[^a-z0-9_]+", "_", str(op.get("name") or "call").lower()).strip("_")[:36] or "call"
            if name in seen:
                suffix = 2
                while f"{name[:32]}_{suffix}" in seen:
                    suffix += 1
                name = f"{name[:32]}_{suffix}"
                issues.append(Issue("fixed", f"Duplicate tool name, renamed to {name}", label))
            if name != op.get("name"):
                op["name"] = name
            seen.add(name)
            renamed = [p["name"] for p in op.get("params") or [] if re.search(r"[^a-zA-Z0-9_.-]", p.get("name", ""))]
            if renamed and op.get("enabled", True):
                issues.append(Issue("fixed", f"Parameter names {', '.join(renamed)} are sent to the model in a safe form", label))
            if not op.get("path", "").startswith("/"):
                issues.append(Issue("error", "Path must start with /", label))
            if op.get("enabled", True):
                enabled += 1
                if method == "DELETE":
                    issues.append(Issue("warning", "Deleting endpoint is enabled (it asks for approval)", label))
                if not (op.get("description") or "").strip():
                    issues.append(Issue("warning", "No description: the assistant will not know when to use it", label))
        if enabled > MAX_TOOLS:
            issues.append(Issue("warning", f"{enabled} endpoints are enabled. Models choose noticeably worse with many tools; "
                                           f"keep around {MAX_TOOLS} or fewer."))
        if enabled == 0:
            issues.append(Issue("warning", "No endpoint is enabled; the assistant cannot use this integration."))
        return issues

    @staticmethod
    def credentials(connector_cls: type[Connector], options: dict, test_key: str | None, shared: dict | None,
                    instance: ConnectorInstance | None, stored_user_secret: dict | None) -> dict | None:
        fields = connector_cls.fields_for(options)
        if not fields:
            return {}
        if test_key:
            key = test_key.strip()
            if connector_cls is CustomApiConnector:
                kind = options.get("auth_type", "none")
                if kind == "basic":
                    user, _, password = key.partition(":")
                    return {"username": user, "password": password}
                return {"token": key} if kind == "bearer" else {"api_key": key}
            return {fields[-1].key: key} if len(fields) == 1 else None
        if shared and any(shared.values()):
            return {k: v.strip() for k, v in shared.items() if isinstance(v, str)}
        if instance and instance.credential_mode == "shared" and instance.shared_secret:
            return vault.decrypt(f"connector:{instance.id}", instance.shared_secret)
        return stored_user_secret

    async def model_check(self, connector: Connector, model: str, user: User) -> dict:
        await connector.prepare()
        tools = connector.tools()
        if not tools:
            return {"ok": True, "model": model, "detail": "No tools to check"}
        client = await model_catalog.client_for(model)
        if not client:
            return {"ok": False, "model": model, "detail": "Model not available"}
        payload = {"model": model, "max_tokens": 5, "user": user.id, "tools": [t.spec() for t in tools],
                   "messages": [{"role": "system", "content": "Reply with OK."}, {"role": "user", "content": "OK?"}]}
        try:
            await client.complete(payload)
            return {"ok": True, "model": model, "detail": f"{model} accepts all {len(tools)} tools"}
        except Exception as exc:
            return {"ok": False, "model": model, "detail": str(exc)[:600]}

    async def smoke(self, connector: Connector) -> list[dict]:
        if not isinstance(connector, CustomApiConnector):
            return []
        results = []
        for op in connector.options.get("operations") or []:
            if len(results) >= SMOKE_LIMIT:
                break
            if not op.get("enabled", True) or (op.get("method") or "GET").upper() != "GET":
                continue
            if "{" in op.get("path", "") or any(p.get("required") for p in op.get("params") or []):
                continue
            label = f"GET {op.get('path')}"
            try:
                output = await connector._request("GET", op["path"], {}, None)
                failed = output.startswith("HTTP 4") or output.startswith("HTTP 5")
                results.append({"operation": label, "name": op.get("name"), "ok": not failed,
                                "detail": output[:160] if failed else "works"})
            except Exception as exc:
                results.append({"operation": label, "name": op.get("name"), "ok": False, "detail": str(exc)[:160]})
        return results

    async def validate(self, user: User, data: dict, others: list[ConnectorInstance],
                       instance: ConnectorInstance | None, stored_user_secret: dict | None) -> dict:
        connector_cls = connector_registry.get(data["kind"])
        if not connector_cls:
            raise BadRequest(f"Unknown integration type {data['kind']}")
        options = dict(data.get("options") or {})
        if "operations" in options:
            options["operations"] = [dict(op, params=[dict(p) for p in op.get("params") or []])
                                     for op in options["operations"]]
        issues = self.lint(data["kind"], data.get("name", ""), data.get("base_url", ""), options,
                           [o for o in others if not instance or o.id != instance.id])
        credentials = self.credentials(connector_cls, options, data.get("test_key"), data.get("shared_credentials"),
                                       instance, stored_user_secret)
        connector = connector_cls(data.get("name") or "check", data.get("base_url", ""), options, credentials or {})
        model = data.get("model") or await model_policy.default()
        model_result = await self.model_check(connector, model, user) if model else None
        connection, smoke = None, []
        if credentials is None:
            issues.append(Issue("warning", "No key to test with: enter a test key (or shared credentials) to check the connection."))
        elif data.get("base_url", "").startswith("http"):
            try:
                connection = {"ok": True, "detail": f"Connected ({await connector.verify()})"}
            except Exception as exc:
                connection = {"ok": False, "detail": str(exc)[:300]}
            if connection["ok"]:
                smoke = await self.smoke(connector)
        blocking = any(i.level == "error" for i in issues) or (model_result and not model_result["ok"]) or \
            (connection is not None and not connection["ok"])
        return {"ok": not blocking, "issues": [asdict(i) for i in issues], "model": model_result,
                "connection": connection, "smoke": smoke, "options": options}


integration_validator = IntegrationValidator()
