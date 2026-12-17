"""
OpenAI-compatible API for programmatic access with personal API keys, with token accounting
and a JSON-level token counter.
"""
import json

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse

from app.api.deps import active_user
from app.core.database import database
from app.models import User
from app.services.llm.client import LLMError
from app.services.llm.model_catalog import model_catalog
from app.services.llm.model_policy import model_policy
from app.services.llm.token_counter import token_counter
from app.services.usage_service import UsageService

router = APIRouter(prefix="/api/v1", tags=["openai"])


async def _record(user_id: str, model: str, payload: dict, usage: dict | None, completion_text: str) -> dict:
    estimated = not usage
    usage = usage or {
        "prompt_tokens": token_counter.count_messages(payload.get("messages") or [], payload.get("tools")),
        "completion_tokens": token_counter.count_text(completion_text),
    }
    usage.setdefault("total_tokens", usage.get("prompt_tokens", 0) + usage.get("completion_tokens", 0))
    async with database.sessionmaker() as session:
        await UsageService(session).record(user_id, "api", model, usage.get("prompt_tokens", 0),
                                           usage.get("completion_tokens", 0), estimated=estimated)
    return usage


@router.get("/models")
async def models(user: User = Depends(active_user)):
    return {"object": "list", "data": [{"id": m.id, "object": "model", "owned_by": m.owned_by}
                                       for m in await model_policy.allowed(user)]}


@router.post("/tokens/count")
async def count_tokens(payload: dict, _: User = Depends(active_user)):
    return token_counter.count_payload(payload)


@router.post("/chat/completions")
async def chat_completions(payload: dict, user: User = Depends(active_user)):
    model = payload.get("model")
    if model not in {m.id for m in await model_policy.allowed(user)}:
        raise HTTPException(403 if await model_catalog.client_for(model or "") else 404,
                            f"Model '{model}' is not available to you")
    client = await model_catalog.client_for(model)
    payload["user"] = user.id
    if not payload.get("stream"):
        try:
            result = await client.complete(payload)
        except LLMError as exc:
            raise HTTPException(502, str(exc))
        text = ((result.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        result["usage"] = await _record(user.id, model, payload, result.get("usage"), text)
        return result

    async def relay():
        text, usage = "", None
        try:
            async for chunk in client.stream(payload):
                usage = chunk.get("usage") or usage
                for choice in chunk.get("choices") or []:
                    text += (choice.get("delta") or {}).get("content") or ""
                yield f"data: {json.dumps(chunk)}\n\n"
        except LLMError as exc:
            yield f"data: {json.dumps({'error': {'message': str(exc)}})}\n\n"
        final = await _record(user.id, model, payload, usage, text)
        if not usage:
            yield f"data: {json.dumps({'object': 'chat.completion.chunk', 'model': model, 'choices': [], 'usage': final})}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(relay(), media_type="text/event-stream")
