"""
Builds the LLM message list for a chat: system prompt for the run phase, compressed summary, team authorship,
attachments (text and images) and a history in which every tool call has its result.
"""
import base64
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from app.models import Chat, Document, Message, MessageStatus, StoredFile, User
from app.services.documents.reader import document_reader
from app.services.placeholders import render_placeholders
from app.services.settings_service import settings_service

CLARIFY_POLICY = (
    "If a request is complex, ambiguous or needs several steps with side effects, first present a short plan "
    "and ask the clarifying questions you need, then wait for the user's answer before acting."
)
DOCUMENT_POLICY = (
    "When the user wants a document, spreadsheet or presentation (or a long text they will want to edit), create it "
    "with create_document instead of writing it into the chat; it opens next to the chat for review and editing."
)
NOTES_POLICY = (
    "You keep notes about this user across chats. When they share something lasting about themselves, their work "
    "or their preferences, or ask you to remember something, save it with remember. If a note turns out to be wrong "
    "or the user asks, delete it with forget. Use the notes naturally; do not recite them unless asked."
)
MAX_IMAGE_BYTES = 5 * 1024 * 1024


@dataclass
class PromptContext:
    user: User
    chat: Chat
    phase: str = "chat"
    tool_names: list[str] = field(default_factory=list)
    authors: dict[str, str] = field(default_factory=dict)
    files: dict[str, StoredFile] = field(default_factory=dict)
    documents: list[Document] = field(default_factory=list)
    brief: str = ""
    systems: list[str] = field(default_factory=list)
    notes: str = ""
    recent_chats: str = ""

    @property
    def is_team(self) -> bool:
        return len(self.authors) > 1


class PromptBuilder:
    def system_prompt(self, ctx: PromptContext) -> str:
        agent = settings_service.section("agent")
        creative = settings_service.section("creative")
        branding = settings_service.section("branding")
        parts = [render_placeholders(agent["system_prompt"].strip(), ctx.user)]
        if branding.get("assistant_name"):
            parts.append(f"Your name is {branding['assistant_name']}.")
        if ctx.phase == "interview":
            parts.append(creative["interview_prompt"])
        elif ctx.phase == "execution":
            parts.append(creative["execution_prompt"] + f"\n\nBRIEF:\n{ctx.brief}")
        elif agent.get("clarify_complex_tasks"):
            parts.append(CLARIFY_POLICY)
        if "create_document" in ctx.tool_names:
            parts.append(DOCUMENT_POLICY)
        parts.append(f"Current date and time (UTC): {datetime.now(timezone.utc):%Y-%m-%d %H:%M}. "
                     f"User: {ctx.user.name} <{ctx.user.email}>.")
        if "remember" in ctx.tool_names:
            parts.append(NOTES_POLICY)
            if ctx.notes:
                parts.append("Your notes about the user (id in brackets):\n" + ctx.notes)
        if ctx.recent_chats:
            parts.append("Your recent conversations with this user (digests from memory; search memory for details "
                         "and for files you created):\n" + ctx.recent_chats)
        if ctx.systems:
            parts.append("Connected company systems you can use through tools:\n"
                         + "\n".join(f"- {s}" for s in ctx.systems))
        if ctx.is_team:
            parts.append("This is a team chat. Members: " + ", ".join(ctx.authors.values())
                         + ". Each user message starts with its author's name in brackets.")
        if ctx.documents:
            parts.append("Documents in this chat:\n" + "\n".join(
                f"- {d.id}: {d.title} ({d.kind}, {d.format}, version {d.version}, last edited by {d.last_editor})"
                for d in ctx.documents))
        if ctx.tool_names:
            parts.append("Tools that change data need the user's approval; the user may deny them.")
        return "\n\n".join(p for p in parts if p)

    def _user_content(self, message: Message, ctx: PromptContext) -> str | list:
        text = message.content or ""
        if ctx.is_team:
            text = f"[{ctx.authors.get(message.author_id or '', 'unknown')}] {text}"
        limit = int(settings_service.get("files", "max_chars_in_context"))
        images = []
        for file_id in message.attachments or []:
            stored = ctx.files.get(file_id)
            if not stored:
                continue
            if document_reader.is_image(stored.filename):
                images.append(stored)
                text += f"\n\n[Image attached: {stored.filename}]"
                continue
            body = stored.text[:limit]
            more = f"\n[truncated: use read_file with file_id={stored.id} and offset={limit}]" if len(stored.text) > limit else ""
            text += f'\n\n<attachment file_id="{stored.id}" name="{stored.filename}">\n{body}{more}\n</attachment>'
        if not images:
            return text
        parts: list = [{"type": "text", "text": text}]
        for stored in images:
            path = Path(stored.path)
            if path.exists() and path.stat().st_size <= MAX_IMAGE_BYTES:
                data = base64.b64encode(path.read_bytes()).decode()
                parts.append({"type": "image_url", "image_url": {"url": f"data:{stored.mime};base64,{data}"}})
        return parts

    def history(self, messages: list[Message], ctx: PromptContext) -> list[dict]:
        usable = [m for m in messages if m.status == MessageStatus.DONE or m.role == "tool"]
        answered = {m.tool_call_id for m in usable if m.role == "tool"}
        result: list[dict] = []
        if ctx.chat.summary:
            result.append({"role": "system", "content": f"Summary of the earlier conversation:\n{ctx.chat.summary}"})
        open_calls: set[str] = set()
        for m in usable:
            if m.role == "tool":
                if m.tool_call_id in open_calls:
                    result.append({"role": "tool", "tool_call_id": m.tool_call_id, "content": m.content})
                continue
            if m.role == "user":
                result.append({"role": "user", "content": self._user_content(m, ctx)})
                continue
            item: dict = {"role": m.role, "content": m.content or ""}
            calls = [c for c in (m.tool_calls or []) if c.get("id") in answered]
            if m.role == "assistant" and calls:
                item["tool_calls"] = calls
                open_calls.update(c["id"] for c in calls)
            elif m.role == "assistant" and not m.content:
                continue
            result.append(item)
        return result


prompt_builder = PromptBuilder()
