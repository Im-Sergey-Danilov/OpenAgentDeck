"""
Telegram bot: long-polls updates (one leader instance), links accounts, lets linked users chat with the agent,
approve tool calls with buttons, and delivers notifications.
"""
import asyncio
import json
import logging

from sqlalchemy import select

from app.core.database import database
from app.core.redis import redis_client
from app.models import Chat, Message, User
from app.services.agent.run_starter import RunStarter
from app.services.approval_gate import approval_gate
from app.services.chat_service import ChatService
from app.services.config_bus import config_bus
from app.services.errors import ServiceError
from app.services.notification_service import notification_service
from app.services.run_stream import run_stream
from app.services.settings_service import settings_service
from app.services.telegram.api import TelegramApi
from app.services.telegram.link_service import TelegramLinkService

log = logging.getLogger(__name__)

HELP = ("Send me a message and I will answer using your Agentic UI account.\n"
        "/new — start a new conversation\n/unlink — disconnect this Telegram account")


class TelegramBot:
    leader_key = "aui:tg:leader"

    def __init__(self) -> None:
        self._task: asyncio.Task | None = None
        self._token = ""
        self.username = ""
        self.last_error = ""

    def _api(self) -> TelegramApi | None:
        cfg = settings_service.section("telegram")
        return TelegramApi(cfg["bot_token"]) if cfg["enabled"] and cfg["bot_token"] else None

    async def reload(self) -> None:
        cfg = settings_service.section("telegram")
        token = cfg["bot_token"] if cfg["enabled"] else ""
        if token == self._token and self._task and not self._task.done():
            return
        await self.stop()
        self._token = token
        if token:
            self._task = asyncio.create_task(self._loop(TelegramApi(token)))

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None

    @staticmethod
    def _explain(exc: Exception) -> str:
        text = str(exc)
        if "Not Found" in text or "Unauthorized" in text:
            return "Telegram rejected the bot token. Copy it again from @BotFather (format 123456789:ABC...)."
        if "Conflict" in text:
            return "Another program is already polling this bot (or a webhook is set). Stop it or remove the webhook."
        return f"Cannot reach Telegram: {text[:200]}"

    async def _loop(self, api: TelegramApi) -> None:
        self.username, self.last_error = "", ""
        while not self.username:
            try:
                self.username = (await api.get_me()).get("username", "")
                self.last_error = ""
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.last_error = self._explain(exc)
                log.warning("telegram bot not ready: %s", self.last_error)
                await asyncio.sleep(30)
        offset = 0
        while True:
            try:
                if not await redis_client.set(self.leader_key, self._token[-8:], nx=True, ex=60):
                    if await redis_client.get(self.leader_key) != self._token[-8:]:
                        await asyncio.sleep(30)
                        continue
                await redis_client.expire(self.leader_key, 60)
                updates = await api.get_updates(offset)
                self.last_error = ""
                for update in updates:
                    offset = update["update_id"] + 1
                    asyncio.create_task(self._handle(api, update))
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.last_error = self._explain(exc)
                log.warning("telegram polling error: %s", self.last_error)
                await asyncio.sleep(5)

    async def _handle(self, api: TelegramApi, update: dict) -> None:
        try:
            if "callback_query" in update:
                await self._callback(api, update["callback_query"])
            elif "message" in update and update["message"].get("text"):
                await self._message(api, update["message"])
        except Exception:
            log.exception("telegram update failed")

    async def _message(self, api: TelegramApi, message: dict) -> None:
        sender, chat_id, text = message["from"], message["chat"]["id"], message["text"].strip()
        async with database.sessionmaker() as session:
            links = TelegramLinkService(session)
            if text.startswith("/start"):
                code = text.partition(" ")[2].strip()
                if code:
                    user_id = await links.redeem(code, sender["id"], chat_id, sender.get("username", ""))
                    user = await session.get(User, user_id) if user_id else None
                    reply = f"Linked to {user.name}. {HELP}" if user else "This link code is invalid or expired."
                    await api.send(chat_id, reply)
                    return
            link = await links.by_telegram(sender["id"])
            if not link:
                await api.send(chat_id, "This Telegram account is not linked. Open Settings → Telegram in the web app.")
                return
            if text == "/unlink":
                await links.unlink(link.user_id)
                await api.send(chat_id, "Unlinked.")
                return
            if text in ("/new", "/start", "/help"):
                if text == "/new":
                    link.chat_id = None
                    await session.commit()
                await api.send(chat_id, "New conversation started." if text == "/new" else HELP)
                return
            if not settings_service.get("telegram", "chat_enabled"):
                await api.send(chat_id, "Chatting through Telegram is disabled; you will only receive notifications.")
                return
            user = await session.get(User, link.user_id)
            chat = await session.get(Chat, link.chat_id) if link.chat_id else None
            if chat is None or chat.owner_id != user.id:
                chat = await ChatService(session).create(user, None, "Telegram")
                link.chat_id = chat.id
                await session.commit()
            try:
                started = await RunStarter(session).start(user, chat, text, origin="telegram")
            except ServiceError as exc:
                await api.send(chat_id, exc.detail)
                return
        asyncio.create_task(self._relay(api, chat_id, started.run_id))

    async def _relay(self, api: TelegramApi, chat_id: int, run_id: str) -> None:
        final_text = ""
        async for _, event in run_stream.follow(run_id):
            kind = event.get("type")
            if kind == "message_end":
                final_text = event["message"].get("content") or final_text
            elif kind == "approval_request":
                await self.send_approval(api, chat_id, run_id, event)
            elif kind == "done":
                await api.send(chat_id, final_text or "(no answer)")
            elif kind == "error":
                await api.send(chat_id, f"Error: {event.get('error')}")
            elif kind == "cancelled":
                await api.send(chat_id, "Stopped.")

    @staticmethod
    async def send_approval(api: TelegramApi, chat_id: int, run_id: str, event: dict) -> None:
        key = f"aui:tg:cb:{run_id[:12]}{event['call_id'][-12:]}"
        await redis_client.set(key, json.dumps({"run_id": run_id, "call_id": event["call_id"]}), ex=86400)
        token = key.rsplit(":", 1)[1]
        try:
            arguments = json.dumps(json.loads(event.get("arguments") or "{}"), ensure_ascii=False, indent=1)
        except json.JSONDecodeError:
            arguments = event.get("arguments", "")
        await api.send(chat_id, f"Allow {event['tool']} ({event.get('source')})?\n{arguments[:3000]}", [[
            {"text": "Approve", "callback_data": f"a|{token}|approve"},
            {"text": "Always", "callback_data": f"a|{token}|always"},
            {"text": "Deny", "callback_data": f"a|{token}|deny"},
        ]])

    async def _callback(self, api: TelegramApi, callback: dict) -> None:
        _, token, decision = (callback.get("data") or "||").split("|")
        target = await redis_client.get(f"aui:tg:cb:{token}")
        async with database.sessionmaker() as session:
            link = await TelegramLinkService(session).by_telegram(callback["from"]["id"])
            if not target or not link:
                await api.answer_callback(callback["id"], "Expired")
                return
            data = json.loads(target)
            message = await session.scalar(select(Message).where(Message.run_id == data["run_id"]).limit(1))
            chat = await session.get(Chat, message.chat_id) if message else None
            if not chat or not await ChatService(session).is_member(link.user_id, chat):
                await api.answer_callback(callback["id"], "Not allowed")
                return
        await approval_gate.resolve(data["run_id"], data["call_id"], decision)
        await api.answer_callback(callback["id"], decision.capitalize())
        if callback.get("message"):
            await api.clear_buttons(callback["message"]["chat"]["id"], callback["message"]["message_id"])

    async def notify(self, user_id: str, text: str, chat_id: str | None) -> None:
        api = self._api()
        if not api:
            return
        async with database.sessionmaker() as session:
            link = await TelegramLinkService(session).for_user(user_id)
        if link and link.notify and (chat_id is None or chat_id != link.chat_id):
            await api.send(link.telegram_chat_id, text)

    async def approval_needed(self, user_id: str, run_id: str, event: dict) -> None:
        api = self._api()
        if not api:
            return
        async with database.sessionmaker() as session:
            link = await TelegramLinkService(session).for_user(user_id)
        if link and link.notify:
            await self.send_approval(api, link.telegram_chat_id, run_id, event)


telegram_bot = TelegramBot()
config_bus.on("settings", telegram_bot.reload)
notification_service.add_channel(telegram_bot)
