"""
Editable documents bound to a chat: create, read, update with versioning, import from files and export.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Chat, Document, User
from app.services.chat_service import ChatService
from app.services.documents.model import FORMAT_KIND, KIND_FORMATS, DocumentContent
from app.services.documents.writer import document_writer
from app.services.errors import BadRequest, NotFound


class DocumentService:
    def __init__(self, session: AsyncSession):
        self.session = session

    @staticmethod
    def resolve_kind(kind: str | None, fmt: str | None) -> tuple[str, str]:
        if fmt and not kind:
            kind = FORMAT_KIND.get(fmt)
        if kind not in KIND_FORMATS:
            raise BadRequest("kind must be text, sheet or slides")
        if not fmt or fmt not in KIND_FORMATS[kind]:
            fmt = KIND_FORMATS[kind][0]
        return kind, fmt

    async def create(self, chat_id: str, created_by: str, title: str, kind: str | None, fmt: str | None,
                     data: dict | None, editor: str = "agent") -> Document:
        kind, fmt = self.resolve_kind(kind, fmt)
        content = DocumentContent.normalise(kind, data) if data else DocumentContent.empty(kind).data
        document = Document(chat_id=chat_id, created_by=created_by, title=title or "Untitled", kind=kind,
                            format=fmt, content=content, last_editor=editor)
        self.session.add(document)
        await self.session.commit()
        return document

    async def get(self, user: User, document_id: str) -> Document:
        document = await self.session.get(Document, document_id)
        if not document:
            raise NotFound("Document not found")
        chat = await self.session.get(Chat, document.chat_id)
        if not chat or not await ChatService(self.session).is_member(user.id, chat):
            raise NotFound("Document not found")
        return document

    async def get_in_chat(self, chat_id: str, document_id: str) -> Document:
        document = await self.session.get(Document, document_id)
        if not document or document.chat_id != chat_id:
            raise NotFound("Document not found in this chat")
        return document

    async def for_chat(self, chat_id: str) -> list[Document]:
        query = select(Document).where(Document.chat_id == chat_id).order_by(Document.created_at)
        return list((await self.session.scalars(query)).all())

    async def update(self, document: Document, data: dict | None, title: str | None, fmt: str | None,
                     editor: str, base_version: int | None = None) -> Document:
        if base_version is not None and base_version != document.version:
            raise BadRequest(f"Document changed meanwhile (now version {document.version}); reload it")
        if data is not None:
            document.content = DocumentContent.normalise(document.kind, data)
        if title:
            document.title = title
        if fmt:
            document.format = self.resolve_kind(document.kind, fmt)[1]
        document.version += 1
        document.last_editor = editor
        await self.session.commit()
        return document

    async def delete(self, document: Document) -> None:
        await self.session.delete(document)
        await self.session.commit()

    @staticmethod
    async def export(document: Document, fmt: str | None = None) -> tuple[bytes, str, str]:
        fmt = fmt or document.format
        data, mime = await document_writer.export(DocumentContent(document.kind, document.content), document.title, fmt)
        safe = "".join(c for c in document.title if c.isalnum() or c in " -_").strip() or "document"
        return data, mime, f"{safe}.{fmt}"
