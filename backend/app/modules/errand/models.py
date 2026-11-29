"""跑腿模块 ORM 映射。

``errands`` 表结构与 ``db/init/01_schema.sql`` 保持一致，仅映射业务需要的列。
``User`` 是临时只读映射：认证与用户模块尚未合并，跑腿模块需要发布者/接单人
展示信息和联系方式快照，因此先映射所需列，待成员 7 提供共享用户模型后再替换。
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """跑腿模块的 ORM 基类，避免依赖尚未合并的公共数据层。"""


def utc_now() -> datetime:
    """返回不带时区信息的 UTC 当前时间，用于写入 MySQL DATETIME(3)。"""
    return datetime.now(UTC).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"),
        primary_key=True,
        autoincrement=True,
    )
    nickname: Mapped[str] = mapped_column(String(32))
    phone: Mapped[str] = mapped_column(String(20))
    avatar_url: Mapped[str] = mapped_column(
        String(512),
        default="/static/avatars/default.png",
    )
    role: Mapped[str] = mapped_column(String(10), default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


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
        "User",
        foreign_keys=[publisher_id],
        lazy="joined",
    )
    accepter: Mapped[User | None] = relationship(
        "User",
        foreign_keys=[accepter_id],
        lazy="joined",
    )
