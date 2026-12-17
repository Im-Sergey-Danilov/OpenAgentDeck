"""
Per-user live notification stream (SSE): announcements, theme changes, finished runs.
"""
from fastapi import APIRouter, Depends

from app.api.deps import current_user
from app.api.sse import sse_response
from app.models import User
from app.services.event_bus import event_bus

router = APIRouter(prefix="/api/events", tags=["events"])


@router.get("")
async def events(user: User = Depends(current_user)):
    async def stream():
        async for event in event_bus.subscribe(user.id):
            yield None, event

    return sse_response(stream())
