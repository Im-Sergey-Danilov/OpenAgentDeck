"""
Stores uploaded files on disk, extracts their text and controls access (owner or chat members).
"""
from __future__ import annotations

import mimetypes
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_config
from app.models import Chat, StoredFile, User
from app.models.base import new_id
from app.services.chat_service import ChatService
from app.services.documents.reader import document_reader
from app.services.errors import BadRequest, NotFound
from app.services.settings_service import settings_service


class FileService:
    root = Path(get_config().data_dir).resolve() / "files"

    def __init__(self, session: AsyncSession):
        self.session = session

    async def upload(self, user: User, filename: str, data: bytes, chat_id: str | None = None,
                     mime: str | None = None) -> StoredFile:
        limit = int(settings_service.get("files", "max_upload_mb")) * 1024 * 1024
        if len(data) > limit:
            raise BadRequest(f"File is larger than {limit // 1024 // 1024} MB")
        if chat_id:
            await ChatService(self.session).get(user, chat_id)
        file_id = new_id()
        path = self.root / user.id / file_id
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        stored = StoredFile(
            id=file_id, owner_id=user.id, chat_id=chat_id, filename=Path(filename).name[:500] or "file",
            mime=mime or mimetypes.guess_type(filename)[0] or "application/octet-stream", size=len(data),
            path=str(path), text=await document_reader.extract_text(filename, data),
        )
        self.session.add(stored)
        await self.session.commit()
        return stored

    async def get(self, user: User, file_id: str) -> StoredFile:
        stored = await self.session.get(StoredFile, file_id)
        if not stored:
            raise NotFound("File not found")
        if stored.owner_id == user.id:
            return stored
        if stored.chat_id:
            chat = await self.session.get(Chat, stored.chat_id)
            if chat and await ChatService(self.session).is_member(user.id, chat):
                return stored
        raise NotFound("File not found")

    async def get_many(self, user: User, file_ids: list[str]) -> list[StoredFile]:
        return [await self.get(user, file_id) for file_id in file_ids]

    async def attach(self, files: list[StoredFile], chat_id: str) -> None:
        for stored in files:
            stored.chat_id = stored.chat_id or chat_id
        await self.session.commit()

    async def for_chat(self, chat_id: str) -> list[StoredFile]:
        query = select(StoredFile).where(StoredFile.chat_id == chat_id).order_by(StoredFile.created_at)
        return list((await self.session.scalars(query)).all())

    async def by_ids(self, file_ids: list[str]) -> dict[str, StoredFile]:
        if not file_ids:
            return {}
        rows = await self.session.scalars(select(StoredFile).where(StoredFile.id.in_(file_ids)))
        return {f.id: f for f in rows.all()}

    @staticmethod
    def read(stored: StoredFile) -> bytes:
        return Path(stored.path).read_bytes()

    async def delete(self, user: User, file_id: str) -> None:
        stored = await self.get(user, file_id)
        if stored.owner_id != user.id:
            raise NotFound("File not found")
        Path(stored.path).unlink(missing_ok=True)
        await self.session.delete(stored)
        await self.session.commit()
