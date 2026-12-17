"""
Application settings editable by admins: defaults, persistence, in-memory cache and live reload.
"""
import copy

from sqlalchemy import select

from app.core.database import database
from app.core.vault import vault
from app.models import AppSetting
from app.services.config_bus import config_bus
from app.services.event_bus import event_bus

DEFAULTS: dict[str, dict] = {
    "general": {
        "app_name": "Agentic UI",
        "signup_enabled": True,
        "default_language": "auto",
        "default_role": "pending",
        "suggestions": [
            "Summarise the attached document in five bullet points",
            "Draft a polite email declining a meeting",
            "Create a spreadsheet to track project tasks",
            "Explain this error message and how to fix it",
        ],
    },
    "agent": {
        "system_prompt": "You are a helpful assistant for company employees. Answer concisely and use tools when they help.",
        "default_model": "",
        "users_choose_model": True,
        "new_models_public": True,
        "task_model": "",
        "max_steps": 8,
        "clarify_complex_tasks": True,
    },
    "sandbox": {
        "enabled": False,
        "min_role": "power_user",
        "network": False,
        "timeout_seconds": 60,
        "memory_mb": 1024,
        "workspace_quota_mb": 1024,
        "terminal_for_users": False,
    },
    "compression": {
        "auto": True,
        "threshold_tokens": 24000,
        "keep_last": 6,
    },
    "branding": {
        "tagline": "Your company AI assistant",
        "logo_url": "",
        "logo_dark_url": "",
        "favicon_url": "",
        "assistant_name": "Assistant",
        "assistant_avatar_url": "",
        "welcome_title": "Hello, {first_name}",
        "welcome_subtitle": "How can I help you today?",
        "login_title": "Welcome to {app}",
        "login_subtitle": "Sign in with your company account",
        "login_image_url": "",
        "composer_disclaimer": "{assistant} can make mistakes. Check important information.",
        "footer_text": "",
        "support_url": "",
    },
    "theme": {
        "logo_url": "",
        "primary": "#2563eb",
        "background": "#ffffff",
        "surface": "#f4f4f5",
        "sidebar": "#fafafa",
        "text": "#18181b",
        "muted": "#71717a",
        "border": "#e4e4e7",
        "radius": "12px",
        "font": "'Inter Variable', Inter, system-ui, sans-serif",
        "default_mode": "system",
        "custom_css": "",
    },
    "admin": {
        "chat_access": True,
    },
    "files": {
        "max_upload_mb": 50,
        "max_chars_in_context": 30000,
    },
    "search": {
        "provider": "duckduckgo",
        "base_url": "",
        "api_key": "",
        "result_count": 5,
        "allow_private_fetch": False,
    },
    "telegram": {
        "enabled": False,
        "bot_token": "",
        "chat_enabled": True,
    },
    "oidc": {
        "enabled": False,
        "display_name": "Keycloak",
        "issuer_url": "",
        "client_id": "",
        "client_secret": "",
        "scopes": "openid email profile",
        "roles_claim": "realm_access.roles",
        "admin_roles": "",
        "power_user_roles": "",
        "user_roles": "",
        "default_role": "pending",
        "auto_create": True,
        "password_login": True,
    },
    "budgets": {
        "enabled": False,
        "provider_id": "",
        "roles": {
            "user": {"max_budget": None, "budget_duration": "30d", "tpm_limit": None, "rpm_limit": None},
            "power_user": {"max_budget": None, "budget_duration": "30d", "tpm_limit": None, "rpm_limit": None},
            "admin": {"max_budget": None, "budget_duration": "30d", "tpm_limit": None, "rpm_limit": None},
        },
    },
    "memory": {
        "enabled": True,
        "interval_minutes": 15,
        "retention_days": 365,
        "embedding_model": "",
        "chat_memory": True,
        "recent_chats_in_prompt": 5,
    },
    "knowledge": {
        "enabled": True,
        "users_can_create": True,
        "embedding_model": "",
        "chunk_chars": 1500,
        "chunk_overlap": 200,
        "top_k": 6,
    },
    "notes": {
        "enabled": True,
        "auto_extract": True,
        "max_notes": 100,
        "prompt_chars": 4000,
        "extraction_prompt": (
            "You maintain a short list of notes about one user so that an assistant remembers them in future chats. "
            "Read the latest exchange and the existing notes. Add a note only for lasting, useful information about "
            "the user: identity and role, projects, people they work with, preferences for answers (language, tone, "
            "format), recurring tasks, tools and systems they use, important decisions and deadlines, or anything "
            "they explicitly ask to remember. Do NOT note small talk, one-off questions, things the assistant said, "
            "general knowledge, secrets, passwords, keys or sensitive personal data (health, finances) unless the user "
            "asked to remember it. Each note is one short self-contained sentence in the user's language, written "
            "about the user (e.g. 'Prefers answers in German.'). If a new fact replaces an existing note, list that "
            "note's id in remove and add the corrected note. Never repeat an existing note. Usually nothing is worth "
            "noting; then return empty lists.\n"
            'Reply with JSON only: {"add": ["..."], "remove": ["note id"]}'
        ),
    },
    "creative": {
        "enabled": True,
        "max_steps": 40,
        "interview_prompt": (
            "CREATIVE TASK MODE - QUESTION PHASE. The user describes one concrete task that you will later carry out "
            "on your own in the background. Do NOT start the work now.\n"
            "1. In your first reply, restate the goal in one sentence, then ask the questions you need as a numbered "
            "list (at most 6 per round). For each question propose a sensible default in brackets so the user can "
            "simply answer 'ok'.\n"
            "2. Ask follow-up rounds only if something essential is still unclear.\n"
            "3. As soon as you know enough, or the user says to go ahead, call start_task with a complete, "
            "self-contained brief: goal, context, inputs and sources, constraints, the exact deliverables "
            "(documents, formats) and acceptance criteria. Use the user's language."
        ),
        "execution_prompt": (
            "CREATIVE TASK MODE - EXECUTION PHASE. You are working alone in the background; the user is not watching "
            "and cannot answer questions. Work through the brief completely:\n"
            "1. First call update_plan with 3-8 concrete steps.\n"
            "2. Execute the steps with the available tools (search, documents, integrations, sandbox). After each step "
            "call update_plan again with updated statuses and short notes.\n"
            "3. Put deliverables into documents with create_document (or files) rather than long chat text.\n"
            "4. Where information is missing, make a reasonable assumption and record it.\n"
            "5. Finish with a final report: what was done, the deliverables, assumptions and open points."
        ),
    },
}

SECRET_FIELDS = {("search", "api_key"), ("telegram", "bot_token"), ("oidc", "client_secret")}
MASK = "••••••••"

PUBLIC_SECTIONS = ("theme", "branding")
PUBLIC_GENERAL_KEYS = ("app_name", "signup_enabled", "suggestions", "default_language")


class SettingsService:
    topic = "settings"

    def __init__(self) -> None:
        self._cache: dict[str, dict] = copy.deepcopy(DEFAULTS)

    async def load(self) -> None:
        async with database.sessionmaker() as session:
            rows = (await session.scalars(select(AppSetting))).all()
        merged = copy.deepcopy(DEFAULTS)
        for row in rows:
            if row.key in merged and isinstance(row.value, dict):
                merged[row.key].update(row.value)
        for section, key in SECRET_FIELDS:
            merged[section][key] = vault.decrypt(vault.system_scope, merged[section][key]).get("v", "").strip() \
                if merged[section][key] else ""
        self._cache = merged

    def section(self, name: str) -> dict:
        return copy.deepcopy(self._cache.get(name, {}))

    def get(self, section: str, key: str):
        return self._cache.get(section, {}).get(key)

    def all_masked(self) -> dict[str, dict]:
        data = copy.deepcopy(self._cache)
        for section, key in SECRET_FIELDS:
            data[section][key] = MASK if data[section][key] else ""
        return data

    def public(self) -> dict:
        general = {k: self._cache["general"][k] for k in PUBLIC_GENERAL_KEYS}
        oidc = self._cache["oidc"]
        auth = {
            "oidc_enabled": bool(oidc["enabled"] and oidc["issuer_url"] and oidc["client_id"]),
            "oidc_name": oidc["display_name"],
            "password_login": bool(oidc["password_login"]) or not oidc["enabled"],
        }
        features = {"creative": bool(self._cache["creative"]["enabled"]),
                    "telegram": bool(self._cache["telegram"]["enabled"] and self._cache["telegram"]["bot_token"])}
        return {"general": general, "auth": auth, "features": features,
                **{s: self.section(s) for s in PUBLIC_SECTIONS}}

    async def update(self, section: str, values: dict) -> dict:
        if section not in DEFAULTS:
            raise KeyError(section)
        allowed = {k: (v.strip() if isinstance(v, str) and isinstance(DEFAULTS[section][k], str)
                       and k not in ("system_prompt", "custom_css", "interview_prompt", "execution_prompt") else v)
                   for k, v in values.items() if k in DEFAULTS[section]}
        for key in [k for k in allowed if (section, k) in SECRET_FIELDS]:
            if allowed[key] == MASK:
                del allowed[key]
            else:
                allowed[key] = vault.encrypt(vault.system_scope, {"v": allowed[key]}) if allowed[key] else ""
        async with database.sessionmaker() as session:
            row = await session.get(AppSetting, section)
            if row is None:
                row = AppSetting(key=section, value={})
                session.add(row)
            row.value = {**(row.value or {}), **allowed}
            await session.commit()
        await self.load()
        await config_bus.notify(self.topic)
        if section in PUBLIC_SECTIONS or section in ("general", "creative", "oidc", "telegram", "agent"):
            await event_bus.broadcast({"type": "settings_changed", "section": section})
        return self.all_masked()[section]


    async def reset(self, section: str) -> dict:
        if section not in DEFAULTS:
            raise KeyError(section)
        async with database.sessionmaker() as session:
            row = await session.get(AppSetting, section)
            if row is not None:
                await session.delete(row)
                await session.commit()
        await self.load()
        await config_bus.notify(self.topic)
        await event_bus.broadcast({"type": "settings_changed", "section": section})
        return self.all_masked()[section]


settings_service = SettingsService()
config_bus.on(SettingsService.topic, settings_service.load)
