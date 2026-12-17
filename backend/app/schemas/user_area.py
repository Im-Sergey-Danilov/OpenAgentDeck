"""
DTOs for the user's own resources: API keys and connector credentials.
"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ApiKeyIn(BaseModel):
    name: str


class ApiKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    hint: str
    created_at: datetime
    last_used_at: datetime | None


class ApiKeyCreated(ApiKeyOut):
    key: str


class IntegrationOut(BaseModel):
    id: str
    name: str
    kind: str
    title: str
    description: str
    base_url: str
    credential_fields: list[dict]
    configured: bool
    managed: bool = False
    credential_help: str = ""


class CredentialIn(BaseModel):
    values: dict[str, str]


class ExecIn(BaseModel):
    command: str
    cwd: str = "/workspace"
