"""
Request and response DTOs for chats, messages and runs.
"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ChatOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    owner_id: str
    mode: str
    title: str
    model: str | None
    auto_approve: bool
    pinned: bool
    archived: bool
    has_summary: bool = False
    created_at: datetime
    updated_at: datetime

    @classmethod
    def of(cls, chat) -> "ChatOut":
        out = cls.model_validate(chat)
        out.has_summary = bool(chat.summary)
        return out


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    seq: int
    role: str
    author_id: str | None
    content: str
    tool_calls: list | None
    tool_call_id: str | None
    name: str | None
    model: str | None
    status: str
    run_id: str | None
    prompt_tokens: int
    completion_tokens: int
    attachments: list | None = None
    reasoning: str | None = None
    created_at: datetime

    def as_event(self) -> dict:
        return self.model_dump(mode="json")


class ChatCreate(BaseModel):
    model: str | None = None
    title: str | None = None
    mode: str = "chat"


class ChatUpdate(BaseModel):
    title: str | None = None
    model: str | None = None
    auto_approve: bool | None = None
    pinned: bool | None = None
    archived: bool | None = None


class SendMessage(BaseModel):
    content: str = ""
    model: str | None = None
    regenerate: bool = False
    attachments: list[str] = []


class RunStarted(BaseModel):
    run_id: str
    user_message: MessageOut | None
    assistant_message: MessageOut


class ApprovalDecision(BaseModel):
    call_id: str
    decision: str


class MemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str


class MembersIn(BaseModel):
    user_ids: list[str]


class FileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    mime: str
    size: int
    chat_id: str | None
    owner_id: str
    created_at: datetime


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    chat_id: str
    title: str
    kind: str
    format: str
    content: dict
    version: int
    last_editor: str
    updated_at: datetime


class DocumentIn(BaseModel):
    title: str | None = None
    kind: str | None = None
    format: str | None = None
    content: dict | None = None
    base_version: int | None = None


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    chat_id: str
    status: str
    brief: str
    result: str
    plan: list = []
    created_at: datetime
    finished_at: datetime | None
