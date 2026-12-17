"""
Contract for connectors that feed the memory engine with what reached the user (mails, messages, ...).
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class MemoryItem:
    kind: str
    external_id: str
    occurred_at: datetime
    sender: str = ""
    recipients: str = ""
    subject: str = ""
    body: str = ""
    location: str = ""
    meta: dict = field(default_factory=dict)


class MemorySource(ABC):
    @abstractmethod
    async def fetch_memory(self, cursor: str) -> tuple[list[MemoryItem], str]:
        """Returns items newer than the cursor and the new cursor."""
