from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Enum, ForeignKey, String, text
from sqlalchemy.dialects.mysql import BIGINT, DATETIME
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AdminAuditLog(Base):
    """Map the existing admin_audit_logs table; do not create or migrate it here."""

    __tablename__ = "admin_audit_logs"

    id: Mapped[int] = mapped_column(BIGINT(unsigned=True), primary_key=True, autoincrement=True)
    admin_id: Mapped[int] = mapped_column(
        BIGINT(unsigned=True), ForeignKey("users.id"), nullable=False
    )
    target_type: Mapped[str] = mapped_column(
        Enum("user", "product", "lost_found", "errand"), nullable=False
    )
    target_id: Mapped[int] = mapped_column(BIGINT(unsigned=True), nullable=False)
    action: Mapped[str] = mapped_column(
        Enum("ban_user", "unban_user", "take_down", "restore", "soft_delete"), nullable=False
    )
    before_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    after_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    client_ip: Mapped[str | None] = mapped_column(String(45), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME(fsp=3), server_default=text("CURRENT_TIMESTAMP(3)"), nullable=False
    )
