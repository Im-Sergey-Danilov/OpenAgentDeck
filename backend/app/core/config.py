"""
Infrastructure configuration loaded from environment variables.
Only bootstrap values live here; everything admins can change is stored in the database
and served by SettingsService.
"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class InfraConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="AUI_", extra="ignore")

    database_url: str = "postgresql+asyncpg://aui:aui@localhost:5432/aui"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = "change-me"
    jwt_ttl_minutes: int = 60 * 24 * 7
    vault_master_key: str = "change-me-too"
    data_dir: str = "./data"
    cors_origins: list[str] = ["http://localhost:5173"]
    static_dir: str | None = None


@lru_cache
def get_config() -> InfraConfig:
    return InfraConfig()
