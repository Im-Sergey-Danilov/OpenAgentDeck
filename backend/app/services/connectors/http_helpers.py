"""
Shared HTTP helper for REST connectors: one request with auth, error mapping and compact JSON output.
"""
import json

import httpx

from app.services.connectors.base import ConnectorError


async def call_json(method: str, url: str, *, headers: dict | None = None, auth: tuple | None = None,
                    params: dict | None = None, json_body=None, data=None, timeout: float = 30, label: str = "API"):
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        response = await client.request(method, url, headers=headers, auth=auth, params=params, json=json_body, data=data)
    if response.status_code in (401, 403):
        raise ConnectorError(f"{label} rejected the credentials ({response.status_code}). Create a new token or key in "
                             f"{label} and save it again under Settings → Integrations.")
    if response.status_code >= 400:
        raise ConnectorError(f"{label} {response.status_code}: {response.text[:300]}")
    if not response.content:
        return {}
    try:
        return response.json()
    except ValueError:
        return response.text


def dump(data, limit: int = 30000) -> str:
    text = json.dumps(data, ensure_ascii=False, indent=1, default=str)
    return text if len(text) <= limit else text[:limit] + "\n...[truncated]"
