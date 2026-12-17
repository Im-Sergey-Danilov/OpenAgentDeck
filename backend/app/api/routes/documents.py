"""
Editable documents of a chat: list, create, read, save user edits (versioned), export and delete.
"""
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, active_user
from app.models import User
from app.schemas.chat import DocumentIn, DocumentOut
from app.services.chat_service import ChatService
from app.services.document_service import DocumentService
from app.services.event_bus import event_bus

router = APIRouter(prefix="/api", tags=["documents"])


async def _broadcast(session: AsyncSession, user: User, document, kind: str = "document_updated") -> None:
    chat = await ChatService(session).get(user, document.chat_id)
    payload = DocumentOut.model_validate(document).model_dump(mode="json")
    for member_id in await ChatService(session).member_ids(chat):
        if member_id != user.id:
            await event_bus.to_user(member_id, {"type": kind, "chat_id": chat.id, "document": payload})


@router.get("/chats/{chat_id}/documents", response_model=list[DocumentOut])
async def list_documents(chat_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    await ChatService(session).get(user, chat_id)
    return await DocumentService(session).for_chat(chat_id)


@router.post("/chats/{chat_id}/documents", response_model=DocumentOut)
async def create_document(chat_id: str, body: DocumentIn, user: User = Depends(active_user),
                          session: AsyncSession = Session):
    await ChatService(session).get(user, chat_id)
    document = await DocumentService(session).create(chat_id, user.id, body.title or "Untitled", body.kind,
                                                     body.format, body.content, editor="user")
    await _broadcast(session, user, document)
    return document


@router.get("/documents/{document_id}", response_model=DocumentOut)
async def get_document(document_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    return await DocumentService(session).get(user, document_id)


@router.put("/documents/{document_id}", response_model=DocumentOut)
async def save_document(document_id: str, body: DocumentIn, user: User = Depends(active_user),
                        session: AsyncSession = Session):
    service = DocumentService(session)
    document = await service.get(user, document_id)
    document = await service.update(document, body.content, body.title, body.format, "user", body.base_version)
    await _broadcast(session, user, document)
    return document


@router.get("/documents/{document_id}/export")
async def export(document_id: str, format: str | None = None, user: User = Depends(active_user),
                 session: AsyncSession = Session):
    document = await DocumentService(session).get(user, document_id)
    try:
        data, mime, filename = await DocumentService.export(document, format)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(400, str(exc))
    headers = {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"}
    return Response(data, media_type=mime, headers=headers)


@router.delete("/documents/{document_id}")
async def delete_document(document_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    service = DocumentService(session)
    document = await service.get(user, document_id)
    await service.delete(document)
    return {"ok": True}
