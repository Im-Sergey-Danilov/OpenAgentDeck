"""
HTTP client for OpenAI-compatible endpoints (LiteLLM, vLLM, OpenAI): models, completions, streaming.
"""
import json
from collections.abc import AsyncIterator

import httpx


class LLMError(RuntimeError):
    pass


class OpenAICompatibleClient:
    def __init__(self, base_url: str, api_key: str | None = None, timeout: float = 600):
        self.base_url = base_url.rstrip("/")
        self._headers = {"Content-Type": "application/json"}
        if api_key:
            self._headers["Authorization"] = f"Bearer {api_key}"
        self._timeout = httpx.Timeout(timeout, connect=10)

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(base_url=self.base_url, headers=self._headers, timeout=self._timeout)

    async def list_models(self) -> list[dict]:
        async with self._client() as client:
            response = await client.get("/models", timeout=10)
            response.raise_for_status()
            return response.json().get("data", [])

    async def complete(self, payload: dict) -> dict:
        async with self._client() as client:
            response = await client.post("/chat/completions", json={**payload, "stream": False})
            if response.status_code >= 400:
                raise LLMError(f"{response.status_code}: {response.text[:500]}")
            return response.json()

    async def embeddings(self, model: str, texts: list[str]) -> list[list[float]]:
        async with self._client() as client:
            response = await client.post("/embeddings", json={"model": model, "input": texts})
            if response.status_code >= 400:
                raise LLMError(f"{response.status_code}: {response.text[:300]}")
            return [item["embedding"] for item in sorted(response.json()["data"], key=lambda d: d["index"])]

    async def stream(self, payload: dict) -> AsyncIterator[dict]:
        body = {**payload, "stream": True, "stream_options": {"include_usage": True}}
        async with self._client() as client:
            async with client.stream("POST", "/chat/completions", json=body) as response:
                if response.status_code >= 400:
                    detail = (await response.aread()).decode(errors="replace")[:500]
                    raise LLMError(f"{response.status_code}: {detail}")
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        return
                    try:
                        yield json.loads(data)
                    except json.JSONDecodeError:
                        continue
