import uuid
from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import ForeignKey, Index, Integer, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.integrations.ai.base import EMBED_DIM
from app.models.base import Base, now_column, uuid_pk


class NoteChunk(Base):
    """A slice of a user's note and its embedding, for semantic search (always per user)."""

    __tablename__ = "note_chunks"
    __table_args__ = (
        UniqueConstraint("user_id", "video_id", "chunk_index"),
        Index(
            "ix_note_chunks_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[uuid.UUID] = uuid_pk()
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    video_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("videos.id"))
    chunk_index: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    # The note revision and embedding model this chunk was built from. A chunk is stale when
    # either differs from the note's current revision or the configured model.
    note_revision: Mapped[int] = mapped_column(Integer)
    embed_model: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBED_DIM))
    created_at: Mapped[datetime] = now_column()
