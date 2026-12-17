"""
Fills {placeholders} in admin-written texts (system prompt, branding) with user and app values.
"""
import re
from datetime import datetime, timezone

from app.models import User
from app.services.settings_service import settings_service

PLACEHOLDER = re.compile(r"\{(name|first_name|email|role|app|assistant|date|time|weekday)\}")


def render_placeholders(text: str, user: User | None) -> str:
    now = datetime.now(timezone.utc)
    values = {
        "name": user.name if user else "",
        "first_name": (user.name.split()[0] if user and user.name else ""),
        "email": user.email if user else "",
        "role": user.role if user else "",
        "app": settings_service.get("general", "app_name") or "",
        "assistant": settings_service.get("branding", "assistant_name") or "Assistant",
        "date": now.strftime("%Y-%m-%d"),
        "time": now.strftime("%H:%M UTC"),
        "weekday": now.strftime("%A"),
    }
    return PLACEHOLDER.sub(lambda m: values[m.group(1)], text or "")
