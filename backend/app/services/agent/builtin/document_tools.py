"""
Agent tools for editable documents (opened in the side-by-side editor) and for files attached to the chat.
"""
import json

from app.core.database import database
from app.models import Document, User
from app.services.agent.tool import Tool, ToolContext, schema
from app.services.document_service import DocumentService
from app.services.documents.model import DocumentContent
from app.services.documents.reader import document_reader
from app.services.file_service import FileService

CONTENT_HELP = (
    'Content by kind. text: {"markdown": "..."}; sheet: {"sheets": [{"name": "Sheet1", "rows": [["A1","B1"],["A2","B2"]]}]} '
    '(cells may hold numbers or =FORMULAS); slides: {"slides": [{"title": "...", "bullets": ["..."], "notes": "..."}]}.'
)


def document_event(document: Document) -> dict:
    return {"type": "document", "document": {
        "id": document.id, "title": document.title, "kind": document.kind, "format": document.format,
        "version": document.version, "content": document.content, "last_editor": document.last_editor,
    }}


class CreateDocumentTool(Tool):
    name = "create_document"
    description = (
        "Create a document (Word/Writer text, Excel/Calc sheet or PowerPoint/Impress slides) that opens next to the chat "
        "so the user can review and edit it, then download it. Use it whenever the user wants a document, report, "
        "letter, table, spreadsheet or presentation. " + CONTENT_HELP
    )
    parameters = schema({
        "title": {"type": "string"},
        "kind": {"type": "string", "enum": ["text", "sheet", "slides"]},
        "format": {"type": "string", "enum": ["docx", "odt", "pdf", "md", "html", "xlsx", "ods", "csv", "pptx", "odp"],
                   "description": "Target file format for download"},
        "content": {"type": "object"},
    }, ["title", "kind", "content"])

    async def run(self, args: dict, ctx: ToolContext) -> str:
        async with database.sessionmaker() as session:
            document = await DocumentService(session).create(
                ctx.chat_id, ctx.user_id, args["title"], args.get("kind"), args.get("format"), args.get("content"))
        await ctx.emit(document_event(document))
        return f"Created document {document.id} '{document.title}' ({document.kind}, {document.format}, version 1). It is open for the user."


class UpdateDocumentTool(Tool):
    name = "update_document"
    description = (
        "Change an existing document. Either pass the full new content, or for text documents a list of "
        "find/replace edits, or for sheets a list of cell updates. Always read the document first if the user may "
        "have edited it. " + CONTENT_HELP
    )
    parameters = schema({
        "document_id": {"type": "string"},
        "content": {"type": "object"},
        "text_edits": {"type": "array", "items": {"type": "object", "properties": {
            "find": {"type": "string"}, "replace": {"type": "string"}}}},
        "cell_updates": {"type": "array", "items": {"type": "object", "properties": {
            "sheet": {"type": "integer"}, "row": {"type": "integer"}, "col": {"type": "integer"},
            "value": {"type": "string"}}}, "description": "Zero-based sheet/row/col indexes"},
        "title": {"type": "string"},
        "format": {"type": "string"},
    }, ["document_id"])

    @staticmethod
    def _apply(document: Document, args: dict) -> dict:
        content = json.loads(json.dumps(document.content))
        if args.get("content"):
            return args["content"]
        if args.get("text_edits") and document.kind == "text":
            markdown = content["markdown"]
            for edit in args["text_edits"]:
                if edit.get("find", "") not in markdown:
                    raise ValueError(f"Text not found: {edit.get('find', '')[:80]}")
                markdown = markdown.replace(edit["find"], edit.get("replace", ""), 1)
            content["markdown"] = markdown
        if args.get("cell_updates") and document.kind == "sheet":
            for update in args["cell_updates"]:
                sheet = content["sheets"][int(update.get("sheet", 0))]
                row, col = int(update["row"]), int(update["col"])
                while len(sheet["rows"]) <= row:
                    sheet["rows"].append([])
                while len(sheet["rows"][row]) <= col:
                    sheet["rows"][row].append("")
                sheet["rows"][row][col] = str(update.get("value", ""))
        return content

    async def run(self, args: dict, ctx: ToolContext) -> str:
        async with database.sessionmaker() as session:
            service = DocumentService(session)
            document = await service.get_in_chat(ctx.chat_id, args["document_id"])
            try:
                content = self._apply(document, args)
            except (ValueError, IndexError, KeyError) as exc:
                return f"Error: {exc}"
            document = await service.update(document, content, args.get("title"), args.get("format"), "agent")
        await ctx.emit(document_event(document))
        return f"Updated document {document.id} to version {document.version}."


class ReadDocumentTool(Tool):
    name = "read_document"
    description = "Read the current content of a document in this chat, including edits made by the user."
    parameters = schema({"document_id": {"type": "string"}}, ["document_id"])

    async def run(self, args: dict, ctx: ToolContext) -> str:
        async with database.sessionmaker() as session:
            document = await DocumentService(session).get_in_chat(ctx.chat_id, args["document_id"])
        return json.dumps({"id": document.id, "title": document.title, "kind": document.kind,
                           "format": document.format, "version": document.version,
                           "last_editor": document.last_editor, "content": document.content}, ensure_ascii=False)


class ListChatFilesTool(Tool):
    name = "list_chat_files"
    description = "List the files attached to this chat (by any member) and the documents created in it."
    parameters = schema({})

    async def run(self, args: dict, ctx: ToolContext) -> str:
        async with database.sessionmaker() as session:
            files = await FileService(session).for_chat(ctx.chat_id)
            documents = await DocumentService(session).for_chat(ctx.chat_id)
        lines = [f"file {f.id}: {f.filename} ({f.mime}, {f.size} bytes, {len(f.text)} chars of text)" for f in files]
        lines += [f"document {d.id}: {d.title} ({d.kind}, {d.format}, v{d.version})" for d in documents]
        return "\n".join(lines) or "No files or documents in this chat."


class ReadFileTool(Tool):
    name = "read_file"
    description = "Read the extracted text of an attached file, in pages of up to 20000 characters."
    parameters = schema({"file_id": {"type": "string"}, "offset": {"type": "integer", "description": "Start character"}},
                        ["file_id"])

    async def run(self, args: dict, ctx: ToolContext) -> str:
        async with database.sessionmaker() as session:
            stored = await FileService(session).get(await session.get(User, ctx.user_id), args["file_id"])
        offset = max(int(args.get("offset") or 0), 0)
        chunk = stored.text[offset: offset + 20000]
        rest = len(stored.text) - offset - len(chunk)
        return chunk + (f"\n\n[{rest} more characters; call again with offset={offset + len(chunk)}]" if rest > 0 else "")


class OpenFileAsDocumentTool(Tool):
    name = "open_file_as_document"
    description = ("Open an attached docx/xlsx/pptx/odt/ods/odp/csv/md file as an editable document next to the chat, "
                   "so it can be changed and exported again.")
    parameters = schema({"file_id": {"type": "string"}}, ["file_id"])

    async def run(self, args: dict, ctx: ToolContext) -> str:
        async with database.sessionmaker() as session:
            files = FileService(session)
            stored = await files.get(await session.get(User, ctx.user_id), args["file_id"])
            content = await document_reader.to_document(stored.filename, files.read(stored))
            if not content:
                return "This file type cannot be opened as an editable document; use read_file instead."
            ext = document_reader.extension(stored.filename)
            document = await DocumentService(session).create(
                ctx.chat_id, ctx.user_id, stored.filename.rsplit(".", 1)[0], content.kind, ext, content.data)
        await ctx.emit(document_event(document))
        return f"Opened as document {document.id} ({document.kind}, {document.format})."


DOCUMENT_TOOLS: list[type[Tool]] = [CreateDocumentTool, UpdateDocumentTool, ReadDocumentTool, ListChatFilesTool,
                                    ReadFileTool, OpenFileAsDocumentTool]
