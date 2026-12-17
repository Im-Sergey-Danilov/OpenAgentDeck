"""
Admin-defined connector instances (e.g. a company wiki) with optional shared service credentials,
and per-user encrypted credentials for them.
"""
from sqlalchemy import Boolean, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, new_id


class ConnectorInstance(Base, TimestampMixin):
    __tablename__ = "connector_instances"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    kind: Mapped[str] = mapped_column(String(64))
    name: Mapped[str] = mapped_column(String(255))
    base_url: Mapped[str] = mapped_column(String(1000))
    options: Mapped[dict] = mapped_column(JSONB, default=dict)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    for_everyone: Mapped[bool] = mapped_column(Boolean, default=True)
    group_ids: Mapped[list] = mapped_column(JSONB, default=list)
    description: Mapped[str] = mapped_column(Text, default="")
    credential_mode: Mapped[str] = mapped_column(String(16), default="user")
    shared_secret: Mapped[str | None] = mapped_column(Text, nullable=True)


class UserCredential(Base, TimestampMixin):
    __tablename__ = "user_credentials"
    __table_args__ = (UniqueConstraint("user_id", "instance_id"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    instance_id: Mapped[str] = mapped_column(ForeignKey("connector_instances.id", ondelete="CASCADE"))
    secret: Mapped[str] = mapped_column(Text)
