"""
Decides which models a user may use: enabled models that are public or shared with one of the user's groups,
optionally locked to the admin's default model for everyone. Admins can always use every enabled model.
"""
from app.core.database import database
from app.models import Role, User
from app.services.group_service import GroupService
from app.services.llm.model_catalog import model_catalog
from app.services.llm.model_registry import ModelView, model_registry
from app.services.settings_service import settings_service


class ModelPolicy:
    def locked(self, user: User) -> bool:
        return not user.has_role(Role.ADMIN) and not settings_service.get("agent", "users_choose_model")

    async def default(self) -> str | None:
        return await model_catalog.default_model(settings_service.get("agent", "default_model"))

    async def _visible(self, user: User) -> list[ModelView]:
        models = [m for m in await model_registry.all() if m.enabled]
        if user.has_role(Role.ADMIN):
            return models
        async with database.sessionmaker() as session:
            groups = await GroupService(session).group_ids_of(user.id)
        return [m for m in models if m.public or groups & set(m.group_ids)]

    async def allowed(self, user: User) -> list[ModelView]:
        visible = await self._visible(user)
        if self.locked(user):
            default = await self.default()
            return [m for m in await model_registry.all() if m.id == default and m.enabled]
        return visible

    @staticmethod
    def personal_default(user: User) -> str | None:
        return (user.preferences or {}).get("default_model") or None

    async def resolve(self, user: User, *candidates: str | None) -> str | None:
        allowed = [m.id for m in await self.allowed(user)]
        for candidate in (*candidates, self.personal_default(user)):
            if candidate and candidate in allowed:
                return candidate
        default = await self.default()
        if default in allowed:
            return default
        return allowed[0] if allowed else None


model_policy = ModelPolicy()
