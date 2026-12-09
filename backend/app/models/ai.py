import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, now_column, uuid_pk

ACTION_KINDS = ("create_path", "flag_revision", "set_goal", "remember")
ACTION_STATUSES = ("pending", "confirmed", "rejected", "failed")


class AiAction(Base):
    """Something the assistant proposed to change. Nothing happens until the student confirms.

    Also the activity feed: every proposal keeps its outcome.
    """

    __tablename__ = "ai_actions"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('create_path', 'flag_revision', 'set_goal', 'remember')", name="kind"
        ),
        CheckConstraint("status IN ('pending', 'confirmed', 'rejected', 'failed')", name="status"),
        Index("ix_ai_actions_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Text)
    # Validated arguments. The summary shown to the student is built from these, not by the model.
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    summary: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="pending")
    result: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = now_column()
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AiMemory(Base):
    """A short fact about the student that the assistant may use. Visible and deletable."""

    __tablename__ = "ai_memories"
    __table_args__ = (
        CheckConstraint("char_length(text) BETWEEN 1 AND 300", name="text_length"),
        Index("ix_ai_memories_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = now_column()
