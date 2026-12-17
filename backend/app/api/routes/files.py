"""
File upload (with text extraction), metadata, download and deletion; chat file listing.
"""
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import Session, active_user
from app.models import User
from app.schemas.chat import FileOut
from app.services.chat_service import ChatService
from app.services.file_service import FileService

router = APIRouter(prefix="/api", tags=["files"])


@router.post("/files", response_model=FileOut)
async def upload(file: UploadFile = File(...), chat_id: str | None = Form(default=None),
                 user: User = Depends(active_user), session: AsyncSession = Session):
    data = await file.read()
    return await FileService(session).upload(user, file.filename or "file", data, chat_id or None, file.content_type)


@router.get("/files/{file_id}", response_model=FileOut)
async def meta(file_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    return await FileService(session).get(user, file_id)


@router.get("/files/{file_id}/content")
async def download(file_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    service = FileService(session)
    stored = await service.get(user, file_id)
    headers = {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(stored.filename)}"}
    return Response(service.read(stored), media_type=stored.mime, headers=headers)


@router.delete("/files/{file_id}")
async def delete(file_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    await FileService(session).delete(user, file_id)
    return {"ok": True}


@router.get("/chats/{chat_id}/files", response_model=list[FileOut])
async def chat_files(chat_id: str, user: User = Depends(active_user), session: AsyncSession = Session):
    await ChatService(session).get(user, chat_id)
    return await FileService(session).for_chat(chat_id)
