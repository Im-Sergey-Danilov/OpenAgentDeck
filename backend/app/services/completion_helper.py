"""
One-shot, non-streaming LLM calls used by internal tasks (titles, summaries), with usage accounting.
"""
from app.core.database import database
from app.services.llm.model_catalog import model_catalog
from app.services.llm.token_counter import token_counter
from app.services.settings_service import settings_service
from app.services.usage_service import UsageService


class CompletionHelper:
    async def run(self, user_id: str, messages: list[dict], source: str, fallback_model: str | None,
                  chat_id: str | None = None, max_tokens: int = 1024) -> str:
        model = await model_catalog.default_model(settings_service.get("agent", "task_model") or fallback_model)
        client = await model_catalog.client_for(model) if model else None
        if not client:
            raise RuntimeError("No model available")
        result = await client.complete({"model": model, "messages": messages, "max_tokens": max_tokens, "user": user_id})
        text = (result.get("choices") or [{}])[0].get("message", {}).get("content") or ""
        usage = result.get("usage") or {}
        prompt = usage.get("prompt_tokens") or token_counter.count_messages(messages)
        completion = usage.get("completion_tokens") or token_counter.count_text(text)
        async with database.sessionmaker() as session:
            await UsageService(session).record(user_id, source, model, prompt, completion, chat_id, not usage)
        return text.strip()


completion_helper = CompletionHelper()
