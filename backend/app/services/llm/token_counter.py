"""
Local token estimation for messages and raw JSON payloads when the provider reports no usage.
"""
import json
import logging

log = logging.getLogger(__name__)


class TokenCounter:
    per_message_overhead = 4

    def __init__(self) -> None:
        self._encoding = None
        self._loaded = False

    def _encoder(self):
        if not self._loaded:
            self._loaded = True
            try:
                import tiktoken
                self._encoding = tiktoken.get_encoding("cl100k_base")
            except Exception:
                log.warning("tiktoken unavailable, falling back to character heuristic")
        return self._encoding

    def count_text(self, text: str) -> int:
        if not text:
            return 0
        encoder = self._encoder()
        return len(encoder.encode(text, disallowed_special=())) if encoder else max(1, len(text) // 4)

    def count_messages(self, messages: list[dict], tools: list[dict] | None = None) -> int:
        total = 3
        for message in messages:
            total += self.per_message_overhead
            content = message.get("content")
            if isinstance(content, list):
                content = " ".join(part.get("text", "") for part in content if isinstance(part, dict))
            total += self.count_text(content or "")
            if message.get("tool_calls"):
                total += self.count_text(json.dumps(message["tool_calls"]))
        if tools:
            total += self.count_text(json.dumps(tools))
        return total

    def count_payload(self, payload: dict) -> dict:
        messages = payload.get("messages") or []
        prompt = self.count_messages(messages, payload.get("tools"))
        return {"prompt_tokens": prompt, "messages": len(messages), "model": payload.get("model")}


token_counter = TokenCounter()
