"""
Server-sent events response helper.
"""
import json
from collections.abc import AsyncIterator

from fastapi.responses import StreamingResponse


def sse_response(events: AsyncIterator[tuple[str | None, dict]]) -> StreamingResponse:
    async def body():
        async for event_id, event in events:
            prefix = f"id: {event_id}\n" if event_id else ""
            yield f"{prefix}data: {json.dumps(event, ensure_ascii=False)}\n\n"

    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return StreamingResponse(body(), media_type="text/event-stream", headers=headers)
