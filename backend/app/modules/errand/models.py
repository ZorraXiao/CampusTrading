"""跑腿模块 ORM 映射（共享平台 Base 与 User 模型）。"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.auth.model import User


def utc_now() -> datetime:
    """返回不带时区信息的 UTC 当前时间，用于写入 MySQL DATETIME(3)。"""
    return datetime.now(UTC).replace(tzinfo=None)


class Errand(Base):
    __tablename__ = "errands"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    publisher_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id"),
        nullable=False,
    )
    accepter_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("users.id"),
        nullable=True,
    )
    start_location: Mapped[str] = mapped_column(String(100))
    end_location: Mapped[str] = mapped_column(String(100))
    fee_cents: Mapped[int] = mapped_column(BigInteger)
    item_desc: Mapped[str] = mapped_column(Text)
    contact_info: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    moderation_status: Mapped[str] = mapped_column(String(20), default="normal")
    taken_down_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_deleted: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
    )

    publisher: Mapped[User] = relationship(
        User,
        foreign_keys=[publisher_id],
        lazy="joined",
    )
    accepter: Mapped[User | None] = relationship(
        User,
        foreign_keys=[accepter_id],
        lazy="joined",
    )
