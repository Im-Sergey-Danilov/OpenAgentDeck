"""
Minimal async client for the Telegram Bot API.
"""
import httpx


class TelegramApi:
    def __init__(self, token: str):
        self._base = f"https://api.telegram.org/bot{token.strip()}"

    async def call(self, method: str, timeout: float = 30, **params) -> dict | list | bool:
        async with httpx.AsyncClient(timeout=timeout + 10) as client:
            response = await client.post(f"{self._base}/{method}", json=params)
        data = response.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram {method}: {data.get('description')}")
        return data["result"]

    async def get_me(self) -> dict:
        return await self.call("getMe")

    async def get_updates(self, offset: int, timeout: int = 25) -> list:
        params = {"offset": offset, "timeout": timeout, "allowed_updates": ["message", "callback_query"]}
        async with httpx.AsyncClient(timeout=timeout + 10) as client:
            response = await client.post(f"{self._base}/getUpdates", json=params)
        data = response.json()
        if not data.get("ok"):
            raise RuntimeError(f"Telegram getUpdates: {data.get('description')}")
        return data["result"]

    async def send(self, chat_id: int, text: str, buttons: list[list[dict]] | None = None) -> None:
        chunks = [text[i: i + 4000] for i in range(0, len(text), 4000)] or [""]
        for index, chunk in enumerate(chunks):
            params = {"chat_id": chat_id, "text": chunk}
            if buttons and index == len(chunks) - 1:
                params["reply_markup"] = {"inline_keyboard": buttons}
            await self.call("sendMessage", **params)

    async def answer_callback(self, callback_id: str, text: str) -> None:
        await self.call("answerCallbackQuery", callback_query_id=callback_id, text=text)

    async def clear_buttons(self, chat_id: int, message_id: int) -> None:
        await self.call("editMessageReplyMarkup", chat_id=chat_id, message_id=message_id,
                        reply_markup={"inline_keyboard": []})
