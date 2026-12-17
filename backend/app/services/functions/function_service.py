"""
Admin management of custom Python functions exposed to the agent as tools.
"""
from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CustomFunction, User
from app.services.errors import BadRequest, NotFound

RESERVED = {"run_command", "web_search", "fetch_url", "create_document", "update_document", "read_document",
            "list_chat_files", "read_file", "open_file_as_document", "memory_search", "memory_overview", "start_task"}

TEMPLATE = '''def run(args: dict, context: dict) -> str:
    """Return text for the model. args follow the JSON schema; context has user and chat info."""
    return f"Hello {context['user']['name']}, you sent {args}"
'''


class FunctionService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list(self) -> list[CustomFunction]:
        return list((await self.session.scalars(select(CustomFunction).order_by(CustomFunction.name))).all())

    async def get(self, function_id: str) -> CustomFunction:
        function = await self.session.get(CustomFunction, function_id)
        if not function:
            raise NotFound("Function not found")
        return function

    async def save(self, function_id: str | None, data: dict) -> CustomFunction:
        name = data.get("name", "")
        if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_]{1,63}", name) or name in RESERVED or "__" in name:
            raise BadRequest("Name must be a unique identifier (letters, digits, single underscores)")
        if "def run" not in data.get("code", ""):
            raise BadRequest("Code must define run(args, context)")
        function = await self.get(function_id) if function_id else CustomFunction()
        for field in ("name", "description", "parameters", "code", "enabled", "requires_approval", "network", "min_role"):
            if field in data and data[field] is not None:
                setattr(function, field, data[field])
        self.session.add(function)
        await self.session.commit()
        return function

    async def delete(self, function_id: str) -> None:
        await self.session.delete(await self.get(function_id))
        await self.session.commit()

    async def available_for(self, user: User) -> list[CustomFunction]:
        from app.models import Role
        result = []
        for function in await self.list():
            try:
                allowed = user.has_role(Role(function.min_role))
            except ValueError:
                allowed = False
            if function.enabled and allowed:
                result.append(function)
        return result
