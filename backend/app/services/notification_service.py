"""
Delivers user notifications to the web UI and, when linked, to Telegram.
"""
import logging

from app.services.event_bus import event_bus

log = logging.getLogger(__name__)


class NotificationService:
    def __init__(self) -> None:
        self._channels: list = []

    def add_channel(self, channel) -> None:
        self._channels.append(channel)

    async def notify(self, user_id: str, text: str, chat_id: str | None = None, kind: str = "info") -> None:
        await event_bus.to_user(user_id, {"type": "notification", "text": text, "chat_id": chat_id, "kind": kind})
        for channel in self._channels:
            try:
                await channel.notify(user_id, text, chat_id)
            except Exception as exc:
                log.warning("notification channel failed: %s", exc)

    async def approval_needed(self, user_id: str, run_id: str, event: dict) -> None:
        for channel in self._channels:
            try:
                await channel.approval_needed(user_id, run_id, event)
            except Exception as exc:
                log.warning("approval channel failed: %s", exc)


notification_service = NotificationService()
