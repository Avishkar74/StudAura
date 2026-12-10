import uuid
from datetime import date, datetime
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.integrations.ai.base import EMBED_DIM
from app.models.base import Base, now_column, uuid_pk

ACTION_KINDS = (
    "create_path",
    "add_videos",
    "flag_revision",
    "set_goal",
    "remember",
    "plan_revision",
    "quiz",
)
# pending -> confirmed/rejected/failed (needs the student); applied -> undone (done directly).
ACTION_STATUSES = ("pending", "confirmed", "rejected", "failed", "applied", "undone")
MEMORY_KINDS = ("goal", "weak_topic", "session", "pace", "preference")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class AiAction(Base):
    """Something the agent proposed or did: the activity feed.

    Big changes (a new path, videos added to a path, the daily goal) wait for the student's
    confirmation. Small, reversible ones (revision plan, memories, quiz results) are applied at
    once with status `applied` and can be undone from the feed.
    """

    __tablename__ = "ai_actions"
    __table_args__ = (
        CheckConstraint(_in("kind", ACTION_KINDS), name="kind"),
        CheckConstraint(_in("status", ACTION_STATUSES), name="status"),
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
    # Why the agent did it, shown in the activity feed. Built by the server, not the model.
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = now_column()
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AiMemory(Base):
    """A short fact about the student that the assistant may use. Visible and deletable."""

    __tablename__ = "ai_memories"
    __table_args__ = (
        CheckConstraint("char_length(text) BETWEEN 1 AND 300", name="text_length"),
        CheckConstraint(_in("kind", MEMORY_KINDS), name="kind"),
        Index("ix_ai_memories_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Text, server_default="preference")
    text: Mapped[str] = mapped_column(Text)
    # Filled lazily; used to pick the memories relevant to the current request.
    embed_model: Mapped[str | None] = mapped_column(Text)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBED_DIM))
    created_at: Mapped[datetime] = now_column()


class AiUsage(Base):
    """Model calls per user per UTC day: the daily cap, shared by every replica."""

    __tablename__ = "ai_usage"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    count: Mapped[int] = mapped_column(Integer, server_default="0")


class AiConversation(Base):
    __tablename__ = "ai_conversations"
    __table_args__ = (Index("ix_ai_conversations_user_updated", "user_id", "updated_at"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = now_column()
    updated_at: Mapped[datetime] = now_column(onupdate=True)


class AiMessage(Base):
    __tablename__ = "ai_messages"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="role"),
        Index("ix_ai_messages_conversation_created", "conversation_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ai_conversations.id", ondelete="CASCADE")
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    # Sources and suggestions shown under an assistant reply, so a reopened chat looks the same.
    extra: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = now_column()


class AiWeeklyReview(Base):
    """One generated review per user per ISO week (Monday), reused until the week ends."""

    __tablename__ = "ai_weekly_reviews"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    week_start: Mapped[date] = mapped_column(Date, primary_key=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = now_column()


class QuizAttempt(Base):
    """A revision quiz. Answers stay on the server until the student submits theirs."""

    __tablename__ = "quiz_attempts"
    __table_args__ = (Index("ix_quiz_attempts_user_created", "user_id", "created_at"),)

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    topic: Mapped[str] = mapped_column(Text)
    questions: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)  # includes correct answers
    sources: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)  # cited note excerpts
    video_ids: Mapped[list[str]] = mapped_column(JSONB)
    score: Mapped[int | None] = mapped_column(Integer)
    total: Mapped[int] = mapped_column(Integer)
    weak_points: Mapped[list[str] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = now_column()
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class VideoEmbedding(Base):
    """Embedding of a video's public metadata (title, channel). Shared like `videos`: it holds
    no user data, and every search joins it to the caller's own library."""

    __tablename__ = "video_embeddings"
    __table_args__ = (
        Index(
            "ix_video_embeddings_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    video_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("videos.id", ondelete="CASCADE"), primary_key=True
    )
    embed_model: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBED_DIM))
    created_at: Mapped[datetime] = now_column()
