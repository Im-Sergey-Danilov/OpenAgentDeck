"""
DTOs for authentication and the current user.
"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class RegisterIn(BaseModel):
    email: EmailStr
    name: str = ""
    password: str = Field(min_length=8)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    name: str
    role: str
    is_superadmin: bool
    created_at: datetime
    last_seen_at: datetime | None = None
    preferences: dict = {}


class TokenOut(BaseModel):
    token: str
    user: UserOut


class ProfileUpdate(BaseModel):
    name: str | None = None
    password: str | None = Field(default=None, min_length=8)
    default_model: str | None = None
    language: str | None = None


class PreferencesOut(BaseModel):
    default_model: str | None = None


class UserAdminUpdate(BaseModel):
    role: str | None = None
    name: str | None = None
    password: str | None = Field(default=None, min_length=8)


class UserCreate(BaseModel):
    email: EmailStr
    name: str = ""
    password: str = Field(min_length=8)
    role: str = "user"
