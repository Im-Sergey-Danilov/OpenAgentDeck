"""
Run event streaming (replayable SSE), tool approvals and cancellation.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, active_user
from app.api.sse import sse_response
from app.models import Chat, Message, User
from app.schemas.chat import ApprovalDecision
from app.services.agent.run_manager import run_manager
from app.services.approval_gate import approval_gate
from app.services.chat_service import ChatService
from app.services.run_stream import run_stream

router = APIRouter(prefix="/api/runs", tags=["runs"])


async def _ensure_owner(session: AsyncSession, user: User, run_id: str) -> None:
    query = select(Chat).join(Message, Message.chat_id == Chat.id).where(Message.run_id == run_id).limit(1)
    chat = await session.scalar(query)
    if not chat or not await ChatService(session).is_member(user.id, chat):
        raise HTTPException(404, "Run not found")


@router.get("/{run_id}/events")
async def events(run_id: str, last_id: str = "0", user: User = Depends(active_user), session: AsyncSession = Session):
    await _ensure_owner(session, user, run_id)
    await session.close()
    if not await run_stream.exists(run_id):
        async def finished():
            yield None, {"type": "gone"}
        return sse_response(finished())
    return sse_response(run_stream.follow(run_id, last_id))


@router.post("/{run_id}/approval")
async def approve(run_id: str, body: ApprovalDecision, user: User = Depends(active_user),
                  session: AsyncSession = Session):
    await _ensure_owner(session, user, run_id)
    if body.decision not in ("approve", "deny", "always"):
        raise HTTPException(400, "Invalid decision")
    await approval_gate.resolve(run_id, body.call_id, body.decision)
    return {"ok": True}


@router.post("/{run_id}/cancel")
async def cancel(run_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    await _ensure_owner(session, user, run_id)
    await run_manager.cancel(run_id)
    return {"ok": True}
