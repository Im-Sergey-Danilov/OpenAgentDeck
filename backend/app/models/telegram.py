"""
Link between an application user and their Telegram account.
"""
from sqlalchemy import BigInteger, Boolean, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin


class TelegramLink(Base, TimestampMixin):
    __tablename__ = "telegram_links"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    telegram_user_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    telegram_chat_id: Mapped[int] = mapped_column(BigInteger)
    username: Mapped[str] = mapped_column(String(255), default="")
    notify: Mapped[bool] = mapped_column(Boolean, default=True)
    chat_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
