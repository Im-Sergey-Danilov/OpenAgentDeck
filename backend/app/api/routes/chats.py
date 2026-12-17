"""
Chat CRUD (personal, team and creative), message history, starting runs, members and compression.
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, active_user
from app.models import User
from app.schemas.chat import (ChatCreate, ChatOut, ChatUpdate, MemberOut, MembersIn, MessageOut, RunStarted,
                              SendMessage, TaskOut)
from app.services.agent.run_starter import RunStarter
from app.services.chat_service import ChatService
from app.services.compression_service import compression_service
from app.services.creative.task_service import CreativeTaskService, TaskStatus, write_brief
from app.services.event_bus import event_bus
from app.services.settings_service import settings_service

router = APIRouter(prefix="/api/chats", tags=["chats"])


@router.get("", response_model=list[ChatOut])
async def list_chats(archived: bool = False, user: User = Depends(active_user), session: AsyncSession = Session):
    return [ChatOut.of(c) for c in await ChatService(session).list(user.id, archived)]


@router.post("", response_model=ChatOut)
async def create_chat(body: ChatCreate, user: User = Depends(active_user), session: AsyncSession = Session):
    if body.mode == "creative":
        if not settings_service.get("creative", "enabled"):
            raise HTTPException(403, "Creative mode is disabled")
        chat = await ChatService(session).create(user, body.model, body.title or "Creative task", "creative")
        await CreativeTaskService(session).create(user.id, chat.id)
        return ChatOut.of(chat)
    return ChatOut.of(await ChatService(session).create(user, body.model, body.title))


@router.get("/{chat_id}", response_model=ChatOut)
async def get_chat(chat_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    return ChatOut.of(await ChatService(session).get(user, chat_id))


@router.patch("/{chat_id}", response_model=ChatOut)
async def update_chat(chat_id: str, body: ChatUpdate, user: User = Depends(active_user),
                      session: AsyncSession = Session):
    service = ChatService(session)
    return ChatOut.of(await service.update(await service.get(user, chat_id), body.model_dump()))


@router.delete("/{chat_id}")
async def delete_chat(chat_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    service = ChatService(session)
    await service.delete(await service.get_owned(user, chat_id))
    return {"ok": True}


@router.get("/{chat_id}/messages", response_model=list[MessageOut])
async def messages(chat_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    service = ChatService(session)
    await service.get(user, chat_id)
    return await service.messages(chat_id)


@router.post("/{chat_id}/messages", response_model=RunStarted)
async def send(chat_id: str, body: SendMessage, user: User = Depends(active_user), session: AsyncSession = Session):
    chat = await ChatService(session).get(user, chat_id)
    started = await RunStarter(session).start(user, chat, body.content, body.model, body.attachments, body.regenerate)
    return RunStarted(
        run_id=started.run_id,
        user_message=MessageOut.model_validate(started.user_message) if started.user_message else None,
        assistant_message=MessageOut.model_validate(started.assistant_message),
    )


@router.post("/{chat_id}/compress", response_model=ChatOut)
async def compress(chat_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    chat = await ChatService(session).get(user, chat_id)
    compressed = await compression_service.compress(chat.id, user.id, chat.model)
    if not compressed:
        raise HTTPException(400, "Not enough messages to compress")
    await session.refresh(chat)
    return ChatOut.of(chat)


@router.get("/{chat_id}/members", response_model=list[MemberOut])
async def members(chat_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    service = ChatService(session)
    return await service.members(await service.get(user, chat_id))


@router.post("/{chat_id}/members", response_model=list[MemberOut])
async def add_members(chat_id: str, body: MembersIn, user: User = Depends(active_user),
                      session: AsyncSession = Session):
    service = ChatService(session)
    chat = await service.get_owned(user, chat_id)
    await service.add_members(chat, body.user_ids)
    for member_id in body.user_ids:
        await event_bus.to_user(member_id, {"type": "chat_shared", "chat_id": chat.id, "title": chat.title,
                                            "by": user.name})
    return await service.members(chat)


@router.delete("/{chat_id}/members/{member_id}")
async def remove_member(chat_id: str, member_id: str, user: User = Depends(active_user),
                        session: AsyncSession = Session):
    service = ChatService(session)
    chat = await service.get(user, chat_id) if member_id == user.id else await service.get_owned(user, chat_id)
    if member_id == chat.owner_id:
        raise HTTPException(400, "The owner cannot leave; delete the chat instead")
    await service.remove_member(chat, member_id)
    await event_bus.to_user(member_id, {"type": "chat_removed", "chat_id": chat.id})
    return {"ok": True}


@router.get("/{chat_id}/task", response_model=TaskOut | None)
async def task(chat_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    await ChatService(session).get(user, chat_id)
    return await CreativeTaskService(session).for_chat(chat_id)


@router.post("/{chat_id}/task/start", response_model=TaskOut)
async def start_task_now(chat_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    chats = ChatService(session)
    chat = await chats.get(user, chat_id)
    tasks = CreativeTaskService(session)
    task = await tasks.for_chat(chat_id)
    if not task or task.status != TaskStatus.INTERVIEW:
        raise HTTPException(400, "This task is not waiting to be started")
    history = await chats.messages(chat_id)
    transcript = "\n\n".join(f"{m.role}: {m.content}" for m in history if m.role in ("user", "assistant") and m.content)
    if not transcript:
        raise HTTPException(400, "Describe the task first")
    brief = await write_brief(user.id, chat_id, chat.model, transcript)
    await tasks.set_status(task, TaskStatus.RUNNING, brief=brief)
    await RunStarter(session).start(user, chat, "", chat.model, phase="execution")
    return task
