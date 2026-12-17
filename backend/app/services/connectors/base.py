"""
Base class for integrations with external software. A connector turns an admin-defined instance
plus one user's credentials into agent tools. New integrations subclass Connector and register.
"""
import re
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from typing import ClassVar

from app.services.agent.tool import FunctionTool, Tool


@dataclass
class Field:
    key: str
    label: str
    secret: bool = False
    required: bool = True
    help: str = ""
    default: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


class ConnectorError(RuntimeError):
    pass


class Connector(ABC):
    kind: ClassVar[str]
    title: ClassVar[str]
    description: ClassVar[str] = ""
    base_url_help: ClassVar[str] = ""
    option_fields: ClassVar[list[Field]] = []
    credential_fields: ClassVar[list[Field]] = []

    def __init__(self, instance_name: str, base_url: str, options: dict, credentials: dict):
        self.instance_name = instance_name
        self.base_url = base_url.rstrip("/")
        self.options = options or {}
        self.credentials = credentials or {}

    @classmethod
    def fields_for(cls, options: dict) -> list[Field]:
        """Credential fields for one instance; most connectors have fixed fields."""
        return cls.credential_fields

    @property
    def tool_prefix(self) -> str:
        slug = re.sub(r"[^a-z0-9]+", "_", self.instance_name.lower()).strip("_")
        return (slug or self.kind)[:24]

    def tool(self, op: str, description: str, parameters: dict, handler, writes: bool = False) -> Tool:
        return FunctionTool(
            name=f"{self.tool_prefix}__{op}"[:64],
            description=f"[{self.instance_name}] {description}",
            parameters=parameters,
            handler=handler,
            requires_approval=writes,
            source=self.instance_name,
        )

    async def prepare(self) -> None:
        """Loads anything tools() needs from the remote system; most connectors need nothing."""

    @abstractmethod
    def tools(self) -> list[Tool]: ...

    @abstractmethod
    async def verify(self) -> str:
        """Checks the credentials and returns a human readable identity."""

    @classmethod
    def describe(cls) -> dict:
        return {
            "kind": cls.kind,
            "title": cls.title,
            "description": cls.description,
            "base_url_help": cls.base_url_help,
            "option_fields": [f.to_dict() for f in cls.option_fields],
            "credential_fields": [f.to_dict() for f in cls.credential_fields],
            "custom": False,
        }
