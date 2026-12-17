"""
Pushes per-role budgets and rate limits to LiteLLM, assigns users to them and resets their spend.
"""
import logging

import httpx
from sqlalchemy import select

from app.core.database import database
from app.core.vault import vault
from app.models import Provider, Role, User
from app.services.errors import BadRequest
from app.services.settings_service import settings_service

log = logging.getLogger(__name__)


class LiteLLMBudgetService:
    @staticmethod
    def enabled() -> bool:
        cfg = settings_service.section("budgets")
        return bool(cfg["enabled"] and cfg["provider_id"])

    async def _client(self) -> httpx.AsyncClient:
        provider_id = settings_service.get("budgets", "provider_id")
        async with database.sessionmaker() as session:
            provider = await session.get(Provider, provider_id) if provider_id else None
        if not provider:
            raise BadRequest("Select the LiteLLM connection in the budget settings")
        key = vault.decrypt(vault.system_scope, provider.api_key_secret).get("api_key", "")
        root = provider.base_url.rstrip("/").removesuffix("/v1")
        return httpx.AsyncClient(base_url=root, headers={"Authorization": f"Bearer {key}"}, timeout=30)

    @staticmethod
    def budget_id(role: str) -> str:
        return f"aui-role-{role}"

    @staticmethod
    def _limits(values: dict) -> dict:
        result = {}
        for key in ("max_budget", "tpm_limit", "rpm_limit"):
            if values.get(key) not in (None, ""):
                result[key] = float(values[key]) if key == "max_budget" else int(values[key])
        if values.get("budget_duration"):
            result["budget_duration"] = values["budget_duration"]
        return result

    async def _post(self, client: httpx.AsyncClient, path: str, body: dict) -> httpx.Response:
        response = await client.post(path, json=body)
        if response.status_code >= 400:
            log.info("litellm %s -> %s %s", path, response.status_code, response.text[:200])
        return response

    async def sync_roles(self) -> list[str]:
        roles = settings_service.get("budgets", "roles") or {}
        done = []
        async with await self._client() as client:
            for role, values in roles.items():
                body = {"budget_id": self.budget_id(role), **self._limits(values)}
                response = await self._post(client, "/budget/update", body)
                if response.status_code >= 400:
                    response = await self._post(client, "/budget/new", body)
                if response.status_code < 400:
                    done.append(role)
        return done

    async def assign(self, user: User) -> None:
        if user.role == Role.PENDING:
            return
        body = {"user_id": user.id, "budget_id": self.budget_id(user.role)}
        async with await self._client() as client:
            response = await self._post(client, "/customer/update", body)
            if response.status_code >= 400:
                await self._post(client, "/customer/new", body)

    async def assign_safe(self, user: User) -> None:
        if not self.enabled():
            return
        try:
            await self.assign(user)
        except Exception as exc:
            log.warning("budget assignment failed for %s: %s", user.email, exc)

    async def sync_all(self) -> dict:
        roles = await self.sync_roles()
        async with database.sessionmaker() as session:
            users = (await session.scalars(select(User))).all()
        for user in users:
            await self.assign(user)
        return {"roles": roles, "users": len(users)}

    async def reset(self, user: User) -> None:
        async with await self._client() as client:
            await self._post(client, "/customer/delete", {"user_ids": [user.id]})
            await self._post(client, "/customer/new", {"user_id": user.id, "budget_id": self.budget_id(user.role)})

    async def spend(self, user_id: str) -> dict:
        async with await self._client() as client:
            response = await client.get("/customer/info", params={"end_user_id": user_id})
        if response.status_code >= 400:
            return {"spend": None}
        data = response.json()
        budget = data.get("litellm_budget_table") or {}
        return {"spend": data.get("spend"), "max_budget": budget.get("max_budget"),
                "budget_reset_at": budget.get("budget_reset_at"), "blocked": data.get("blocked")}


budget_service = LiteLLMBudgetService()
