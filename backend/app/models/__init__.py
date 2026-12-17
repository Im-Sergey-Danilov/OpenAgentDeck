"""
Imports every ORM entity so metadata is complete for Alembic and queries.
"""
from app.models.base import Base
from app.models.user import User, Role
from app.models.group import Group, GroupMember
from app.models.chat import Chat, ChatMember, Message, MessageStatus
from app.models.provider import Provider
from app.models.api_key import ApiKey
from app.models.setting import AppSetting
from app.models.announcement import Announcement
from app.models.connector import ConnectorInstance, UserCredential
from app.models.usage import UsageRecord
from app.models.file import StoredFile
from app.models.document import Document
from app.models.telegram import TelegramLink
from app.models.memory import MemoryCursor, MemoryEvent
from app.models.task import CreativeTask
from app.models.function import CustomFunction
from app.models.model_config import ModelConfig
from app.models.note import UserNote
from app.models.knowledge import KnowledgeBase, KnowledgeChunk, KnowledgeFile

__all__ = [
    "Base", "User", "Role", "Group", "GroupMember", "Chat", "Message", "MessageStatus",
    "Provider", "ApiKey", "AppSetting", "Announcement", "ConnectorInstance", "UserCredential",
    "UsageRecord", "ChatMember", "StoredFile", "Document", "TelegramLink", "MemoryEvent", "MemoryCursor",
    "CreativeTask", "CustomFunction", "ModelConfig", "UserNote", "KnowledgeBase", "KnowledgeFile", "KnowledgeChunk",
]
