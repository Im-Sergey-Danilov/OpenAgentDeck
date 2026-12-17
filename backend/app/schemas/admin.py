"""
DTOs for admin-managed resources: providers, groups, connectors, announcements.
"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ProviderIn(BaseModel):
    name: str
    kind: str = "openai"
    base_url: str
    api_key: str | None = None
    enabled: bool = True
    model_allowlist: list[str] = []


class ProviderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    kind: str
    base_url: str
    enabled: bool
    model_allowlist: list[str]
    has_api_key: bool = False

    @classmethod
    def of(cls, provider) -> "ProviderOut":
        out = cls.model_validate(provider)
        out.has_api_key = bool(provider.api_key_secret)
        return out


class GroupIn(BaseModel):
    name: str
    description: str = ""
    member_ids: list[str] = []


class GroupOut(BaseModel):
    id: str
    name: str
    description: str
    member_ids: list[str]


class ConnectorIn(BaseModel):
    kind: str
    name: str
    base_url: str
    options: dict = {}
    enabled: bool = True
    for_everyone: bool = True
    group_ids: list[str] = []
    description: str = ""
    credential_mode: str = "user"
    shared_credentials: dict[str, str] | None = None
    clear_shared_credentials: bool = False


class ConnectorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    kind: str
    name: str
    base_url: str
    options: dict
    enabled: bool
    for_everyone: bool
    group_ids: list[str]
    description: str
    credential_mode: str
    has_shared_credentials: bool = False

    @classmethod
    def of(cls, instance) -> "ConnectorOut":
        out = cls.model_validate(instance)
        out.has_shared_credentials = bool(instance.shared_secret)
        return out


class OpenApiIn(BaseModel):
    url: str | None = None
    text: str | None = None


class AnnouncementIn(BaseModel):
    title: str
    body: str = ""
    level: str = "info"
    active: bool = True
    expires_at: datetime | None = None


class AnnouncementOut(AnnouncementIn):
    model_config = ConfigDict(from_attributes=True)

    id: str
    created_at: datetime


class AiSetupIn(BaseModel):
    model: str
    url: str | None = None
    text: str | None = None
    base_url: str | None = None
    notes: str | None = None
    test_key: str | None = None


class ValidateIn(BaseModel):
    kind: str
    name: str = ""
    base_url: str = ""
    options: dict = {}
    credential_mode: str = "user"
    shared_credentials: dict[str, str] | None = None
    test_key: str | None = None
    instance_id: str | None = None
    model: str | None = None
