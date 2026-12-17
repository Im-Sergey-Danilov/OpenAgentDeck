"""
Odoo ERP connector over JSON-RPC: search and read any model the user may access, and create records.
"""
from app.services.agent.tool import Tool, schema
from app.services.connectors.base import Connector, ConnectorError, Field
from app.services.connectors.http_helpers import call_json, dump


class OdooConnector(Connector):
    kind = "odoo"
    title = "Odoo"
    description = "ERP/CRM data: search and read records of any model (partners, sales, invoices, tasks), create records."
    base_url_help = "Odoo URL, e.g. https://erp.example.com"
    option_fields = [Field("database", "Database name")]
    credential_fields = [Field("login", "Login"), Field("api_key", "API key or password", secret=True)]

    async def _rpc(self, service: str, method: str, *args):
        body = {"jsonrpc": "2.0", "method": "call", "params": {"service": service, "method": method, "args": list(args)}}
        data = await call_json("POST", f"{self.base_url}/jsonrpc", json_body=body, label="Odoo")
        if data.get("error"):
            raise ConnectorError(data["error"].get("data", {}).get("message") or data["error"].get("message"))
        return data.get("result")

    async def _uid(self) -> int:
        uid = await self._rpc("common", "login", self.options.get("database", ""), self.credentials.get("login", ""),
                              self.credentials.get("api_key", ""))
        if not uid:
            raise ConnectorError("Odoo login failed")
        return uid

    async def _execute(self, model: str, method: str, *args, **kwargs):
        uid = await self._uid()
        return await self._rpc("object", "execute_kw", self.options.get("database", ""), uid,
                               self.credentials.get("api_key", ""), model, method, list(args), kwargs)

    async def verify(self) -> str:
        return f"uid {await self._uid()}"

    async def search(self, args: dict) -> str:
        records = await self._execute(args["model"], "search_read", args.get("domain") or [],
                                      fields=args.get("fields") or ["display_name"], limit=min(int(args.get("limit") or 20), 100))
        return dump(records)

    async def fields(self, args: dict) -> str:
        info = await self._execute(args["model"], "fields_get", attributes=["string", "type", "relation"])
        return dump({k: v for k, v in list(info.items())[:200]})

    async def create(self, args: dict) -> str:
        record_id = await self._execute(args["model"], "create", args["values"])
        return f"Created {args['model']} record {record_id}."

    def tools(self) -> list[Tool]:
        return [
            self.tool("search_records", "search_read on a model, e.g. model res.partner, domain [[\"name\",\"ilike\",\"acme\"]].",
                      schema({"model": {"type": "string"}, "domain": {"type": "array"},
                              "fields": {"type": "array", "items": {"type": "string"}}, "limit": {"type": "integer"}},
                             ["model"]), self.search),
            self.tool("describe_model", "List the fields of a model.", schema({"model": {"type": "string"}}, ["model"]),
                      self.fields),
            self.tool("create_record", "Create a record.", schema({"model": {"type": "string"}, "values": {"type": "object"}},
                                                                  ["model", "values"]), self.create, writes=True),
        ]
