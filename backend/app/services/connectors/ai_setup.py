"""
AI-assisted setup of Custom API integrations: finds and reads an OpenAPI spec, asks an admin-chosen model to
describe the system, choose authentication and user instructions, and name/describe/select every endpoint,
then optionally tests the connection with a provided key. The result is a proposal the admin reviews.
"""
import json
import logging
import re

import httpx

from app.core.database import database
from app.models import User
from app.services.connectors.openapi_importer import openapi_importer
from app.services.errors import BadRequest
from app.services.llm.model_catalog import model_catalog
from app.services.llm.token_counter import token_counter
from app.services.usage_service import UsageService

log = logging.getLogger(__name__)

SPEC_PATHS = ("/openapi.json", "/openapi.yaml", "/swagger.json", "/v3/api-docs", "/api/openapi.json",
              "/api/swagger.json", "/swagger/v1/swagger.json", "/api-docs", "/api/v1/openapi.json",
              "/docs/openapi.json", "/api/docs/openapi.json", "/doc.json", "/api/v3/openapi.json",
              "/v2/swagger.json", "/api/v2/swagger.json")
AUTH_TYPES = ("none", "bearer", "header", "query", "basic")
BATCH = 40

SYSTEM_PROMPT = (
    "You are an API integration designer. You turn an OpenAPI description into tools for an AI assistant that "
    "company employees use. Be concrete and brief. Reply with a single JSON object and nothing else.\n"
    "Rules:\n"
    "- Enable only the endpoints employees need for everyday questions and tasks: usually 8-15, never more than 20 "
    "unless the admin asks. Prefer search/list/get endpoints and the main create/update actions. Disable admin, "
    "configuration, bulk, export/import, internal, duplicate and rarely useful endpoints.\n"
    "- Do not enable endpoints that duplicate integrations that already exist (listed below), unless the admin asks.\n"
    "- tool_name: unique, lowercase snake_case verb_noun (search_, list_, get_, create_, update_, delete_), max 36 "
    "characters, no system name prefix.\n"
    "- description: start with 'Use when …', then what it returns; mention important filters. Max 2 sentences.\n"
    "- writes is true for every endpoint that creates, changes or deletes anything.\n"
    "- Parameter descriptions: state the format with an example (dates as YYYY-MM-DD or ISO 8601, ids are numbers, "
    "lists are arrays).\n"
    "- verify_path must be a GET endpoint without path parameters that needs authentication and is cheap."
)

OVERVIEW_SCHEMA = """{
 "name": "short display name of the system, e.g. 'HR Portal'",
 "system_description": "1-2 sentences for the assistant: what this system is and when to use it",
 "auth": {"type": "none|bearer|header|query|basic", "header_name": "for type header, e.g. X-API-Key", "query_name": "for type query"},
 "credential_mode": "user if each employee has their own account/key in that system, shared if one service account fits",
 "credential_help": "1-2 sentences telling the person who enters the key where to find or create it (empty if auth is none)",
 "verify_path": "a GET path without path parameters that needs authentication, for a connection test",
 "operations": [OPERATION, ...]
}"""

OPERATION_SCHEMA = """{"id": "the id given", "tool_name": "snake_case verb_noun, max 36 chars, e.g. search_employees",
 "description": "when the assistant should use it and what it returns (max 2 sentences)",
 "enabled": true if useful for employees' everyday questions/tasks, false for admin, internal, bulk, destructive or redundant endpoints,
 "writes": true if it creates, changes or deletes data,
 "params": {"param_name": "clearer description, mention format/units/examples"}}"""


class ApiSetupAssistant:
    SPEC_LINK = re.compile(
        r"""(?:\burl|configUrl|spec-url|specUrl|spec_url)\s*[:=]\s*["']([^"']+\.(?:json|ya?ml)[^"']*)["']"""
        r"""|href=["']([^"']+(?:openapi|swagger|api-docs|doc)[^"']*\.(?:json|ya?ml))["']""", re.I)

    async def _fetch(self, client: httpx.AsyncClient, url: str, notes: list[str], depth: int = 0) -> dict | None:
        try:
            response = await client.get(url)
        except httpx.HTTPError:
            return None
        if response.history and "login" in str(response.url).lower():
            notes.append(f"{url} redirects to a login page; that documentation is only visible to logged-in browser users.")
            return None
        if response.status_code in (401, 403):
            notes.append(f"{url} needs authentication ({response.status_code}).")
            return None
        if response.status_code >= 400:
            return None
        try:
            return await openapi_importer.load(None, response.text)
        except Exception:
            pass
        if depth == 0 and "html" in response.headers.get("content-type", ""):
            sources = [response.text]
            scripts = re.findall(r"""<script[^>]+src=["']([^"']+\.js)["']""", response.text, re.I)
            for script in scripts[:6]:
                script_url = response.url.join(script)
                if script_url.host != response.url.host:
                    continue
                try:
                    sources.append((await client.get(script_url)).text)
                except httpx.HTTPError:
                    continue
            for source in sources:
                for match in self.SPEC_LINK.finditer(source):
                    link = str(response.url.join(match.group(1) or match.group(2)))
                    spec = await self._fetch(client, link, notes, depth + 1)
                    if spec:
                        return spec
        return None

    @staticmethod
    def _candidates(url: str | None, base_url: str | None) -> list[str]:
        targets: list[str] = []
        if url:
            clean = url.rstrip("/")
            targets += [url, clean + ".json", clean + "/json", clean + ".yaml", clean + "/openapi.json", clean + "/swagger.json"]
        root = (base_url or url or "").rstrip("/")
        if root:
            parsed = httpx.URL(root)
            origin = f"{parsed.scheme}://{parsed.host}" + (f":{parsed.port}" if parsed.port else "")
            parent = root.rsplit("/", 1)[0] if root.count("/") > 2 else root
            for prefix in dict.fromkeys((root, parent, origin)):
                targets += [prefix + path for path in SPEC_PATHS]
        return list(dict.fromkeys(targets))

    async def find_spec(self, url: str | None, text: str | None, base_url: str | None,
                        headers: dict | None = None) -> tuple[dict, str]:
        if text:
            return await openapi_importer.load(None, text), "pasted"
        targets = self._candidates(url or base_url, base_url)
        if not targets:
            raise BadRequest("Give a spec URL, the API's base URL, or paste the spec")
        notes: list[str] = []
        async with httpx.AsyncClient(timeout=15, follow_redirects=True, headers=headers or {}) as client:
            for target in targets:
                spec = await self._fetch(client, target, notes)
                if spec:
                    return spec, target
        hint = " ".join(dict.fromkeys(notes))
        raise BadRequest(("No OpenAPI/Swagger description found. " + hint +
                          " Open the documentation in your browser, download its JSON/YAML spec and paste it instead.").strip())

    @staticmethod
    def auth_from_spec(spec: dict) -> dict:
        schemes = (spec.get("components") or {}).get("securitySchemes") or spec.get("securityDefinitions") or {}
        for scheme in schemes.values():
            kind, where = scheme.get("type"), scheme.get("in")
            if kind == "apiKey" and where == "header":
                return {"type": "header", "header_name": scheme.get("name", "X-API-Key")}
            if kind == "apiKey" and where == "query":
                return {"type": "query", "query_name": scheme.get("name", "api_key")}
            if kind == "http" and scheme.get("scheme", "").lower() == "basic" or kind == "basic":
                return {"type": "basic"}
            if kind in ("http", "oauth2", "openIdConnect"):
                return {"type": "bearer"}
        return {"type": "none"}

    @staticmethod
    def _describe_operations(operations: list[dict], offset: int) -> str:
        lines = []
        for i, op in enumerate(operations):
            params = ", ".join(f"{p['name']}({p['in']},{p['type']}{',required' if p.get('required') else ''})"
                               for p in op["params"])
            lines.append(f"op{offset + i} | {op['method']} {op['path']} | {op['description'][:200]} | params: {params or '-'}")
        return "\n".join(lines)

    @staticmethod
    def _parse(text: str) -> dict:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            raise ValueError("no JSON object in the model's reply")
        return json.loads(match.group(0))

    async def _ask(self, model: str, user: User, prompt: str) -> dict:
        client = await model_catalog.client_for(model)
        if not client:
            raise BadRequest(f"Model '{model}' is not available")
        messages = [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}]
        payload = {"model": model, "messages": messages, "max_tokens": 8000, "temperature": 0.2, "user": user.id}
        try:
            result = await client.complete({**payload, "response_format": {"type": "json_object"}})
        except Exception:
            result = await client.complete(payload)
        text = (result.get("choices") or [{}])[0].get("message", {}).get("content") or ""
        usage = result.get("usage") or {}
        async with database.sessionmaker() as session:
            await UsageService(session).record(
                user.id, "integration_setup", model,
                usage.get("prompt_tokens") or token_counter.count_messages(messages),
                usage.get("completion_tokens") or token_counter.count_text(text), estimated=not usage)
        try:
            return self._parse(text)
        except (ValueError, json.JSONDecodeError) as exc:
            raise BadRequest(f"The model did not return usable JSON ({exc}). Try a stronger model.")

    @staticmethod
    def _apply(operations: list[dict], answers: list[dict], offset: int) -> None:
        by_id = {str(a.get("id")): a for a in answers if isinstance(a, dict)}
        for i, op in enumerate(operations):
            answer = by_id.get(f"op{offset + i}")
            if not answer:
                continue
            name = re.sub(r"[^a-z0-9_]+", "_", str(answer.get("tool_name") or op["name"]).lower()).strip("_")[:36]
            op["name"] = name or op["name"]
            op["description"] = str(answer.get("description") or op["description"])[:600]
            op["enabled"] = bool(answer.get("enabled", op["enabled"]))
            op["writes"] = bool(answer.get("writes", op["writes"]))
            better = answer.get("params") or {}
            for param in op["params"]:
                if isinstance(better, dict) and better.get(param["name"]):
                    param["description"] = str(better[param["name"]])[:300]

    @staticmethod
    def _dedupe(operations: list[dict]) -> None:
        seen: dict[str, int] = {}
        for op in operations:
            count = seen.get(op["name"], 0)
            seen[op["name"]] = count + 1
            if count:
                op["name"] = f"{op['name'][:32]}_{count + 1}"

    @staticmethod
    def _origin(address: str) -> str:
        parsed = httpx.URL(address)
        return f"{parsed.scheme}://{parsed.host}" + (f":{parsed.port}" if parsed.port else "")

    def _api_base(self, spec_base: str, source: str, given: str | None) -> str:
        reference = given if given and given.startswith("http") else (source if source.startswith("http") else "")
        if spec_base.startswith("/") and reference:
            return (self._origin(reference) + spec_base).rstrip("/")
        if spec_base.startswith("http"):
            spec_host = httpx.URL(spec_base).host
            if reference and spec_host in ("localhost", "127.0.0.1", "0.0.0.0") and httpx.URL(reference).host != spec_host:
                return (self._origin(reference) + httpx.URL(spec_base).path).rstrip("/")
            return spec_base.rstrip("/")
        if reference and given:
            return given.rstrip("/") if not re.search(r"(doc|swagger|openapi|redoc)", given, re.I) else self._origin(given)
        return self._origin(reference) if reference else ""

    async def run(self, user: User, model: str, url: str | None, text: str | None, base_url: str | None,
                  notes: str | None, test_key: str | None, others: list | None = None) -> dict:
        probe_headers = {}
        if test_key:
            probe_headers = {"Authorization": f"Bearer {test_key.strip()}", "X-API-Key": test_key.strip()}
        spec, source = await self.find_spec(url, text, base_url, probe_headers)
        converted = openapi_importer.convert(spec)
        operations = converted["operations"]
        resolved_base = base_url.strip().rstrip("/") if base_url and base_url.strip() else \
            self._api_base(converted["base_url"], source, url)
        if not resolved_base.startswith(("http://", "https://")):
            raise BadRequest("The spec does not say where the API is. Enter the API's base URL "
                             "(e.g. https://intranet.example.com/api) and run the setup again.")
        info = spec.get("info") or {}
        fallback_auth = self.auth_from_spec(spec)
        schemes = (spec.get("components") or {}).get("securitySchemes") or spec.get("securityDefinitions") or {}
        warnings: list[str] = []

        existing = "\n".join(f"- {o.name} ({o.kind}): {o.description or o.base_url}" for o in others or []) or "none"
        overview_prompt = (
            f"Admin's wishes: {notes or 'make the useful everyday endpoints available'}\n"
            f"Integrations that already exist:\n{existing}\n\n"
            f"API title: {info.get('title', '')}\nAPI description: {(info.get('description') or '')[:1500]}\n"
            f"Servers: {json.dumps(spec.get('servers') or spec.get('host') or [])[:300]}\n"
            f"Security schemes: {json.dumps(schemes)[:1500]}\n\n"
            f"Operations (id | method path | summary | params):\n{self._describe_operations(operations[:BATCH], 0)}\n\n"
            f"Return JSON of this shape (OPERATION = {OPERATION_SCHEMA}):\n{OVERVIEW_SCHEMA}"
        )
        overview = await self._ask(model, user, overview_prompt)
        self._apply(operations[:BATCH], overview.get("operations") or [], 0)
        for offset in range(BATCH, len(operations), BATCH):
            batch = operations[offset: offset + BATCH]
            prompt = (f"Same API: {overview.get('name') or info.get('title', '')} — {overview.get('system_description', '')}\n"
                      f"Admin's wishes: {notes or 'make the useful everyday endpoints available'}\n\n"
                      f"Operations:\n{self._describe_operations(batch, offset)}\n\n"
                      f'Return JSON: {{"operations": [{OPERATION_SCHEMA}, ...]}}')
            try:
                self._apply(batch, (await self._ask(model, user, prompt)).get("operations") or [], offset)
            except BadRequest as exc:
                warnings.append(f"Endpoints {offset + 1}-{offset + len(batch)} kept their original descriptions: {exc.detail}")
        self._dedupe(operations)

        auth = overview.get("auth") if isinstance(overview.get("auth"), dict) else {}
        auth_type = auth.get("type") if auth.get("type") in AUTH_TYPES else fallback_auth["type"]
        options = {
            "auth_type": auth_type,
            "auth_header": auth.get("header_name") or fallback_auth.get("header_name") or "X-API-Key",
            "auth_query": auth.get("query_name") or fallback_auth.get("query_name") or "api_key",
            "verify_path": overview.get("verify_path") or "",
            "operations": operations,
            "credential_help": str(overview.get("credential_help") or "")[:500],
        }
        from app.services.connectors.validator import integration_validator
        report = None
        if resolved_base:
            report = await integration_validator.validate(user, {
                "kind": "custom_api", "name": overview.get("name") or "check", "base_url": resolved_base,
                "options": options, "test_key": test_key, "model": model}, list(others or []), None, None)
            options = report["options"]
            failing = {s["name"] for s in report["smoke"] if not s["ok"]}
            for op in options["operations"]:
                if op["name"] in failing:
                    op["enabled"] = False
            if failing:
                warnings.append(f"Switched off {len(failing)} endpoint(s) that failed the live test: {', '.join(sorted(failing))}")
        test = report["connection"] if report else None
        return {
            "source": source, "model": model, "warnings": warnings, "test": test,
            "name": str(overview.get("name") or info.get("title") or "Custom API")[:80],
            "description": str(overview.get("system_description") or info.get("description") or "")[:1000],
            "base_url": resolved_base,
            "credential_mode": "shared" if overview.get("credential_mode") == "shared" else "user",
            "options": options,
            "enabled_count": sum(1 for op in options["operations"] if op["enabled"]),
            "total_count": len(options["operations"]),
            "report": report,
        }


api_setup_assistant = ApiSetupAssistant()
