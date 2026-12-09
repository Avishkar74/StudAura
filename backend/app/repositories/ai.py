"""AI data access. Every function filters by `user_id` (CLAUDE.md rule 1)."""

import uuid

from sqlalchemy import ColumnElement, and_, delete, exists, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import NoteChunk, User, Video, VideoNote

_TEXT = func.regexp_replace(VideoNote.body, "<[^>]*>", " ", "g")


async def get_opt_in(db: AsyncSession, user_id: uuid.UUID) -> bool:
    # A fresh read, not the cached user row: withdrawing consent must take effect at once.
    value = (
        await db.execute(select(User.ai_opt_in).where(User.id == user_id))
    ).scalar_one_or_none()
    return bool(value)


async def set_opt_in(db: AsyncSession, user_id: uuid.UUID, enabled: bool) -> None:
    await db.execute(update(User).where(User.id == user_id).values(ai_opt_in=enabled))
    if not enabled:
        await db.execute(delete(NoteChunk).where(NoteChunk.user_id == user_id))


async def indexed_note_count(db: AsyncSession, user_id: uuid.UUID, model: str) -> int:
    return int(
        (
            await db.execute(
                select(func.count(func.distinct(NoteChunk.video_id))).where(
                    NoteChunk.user_id == user_id, NoteChunk.embed_model == model
                )
            )
        ).scalar_one()
    )


def _stale(user_id: uuid.UUID, model: str):  # type: ignore[no-untyped-def]
    """Notes whose chunks are missing or built from an older revision or another model."""
    current = exists().where(
        NoteChunk.user_id == VideoNote.user_id,
        NoteChunk.video_id == VideoNote.video_id,
        NoteChunk.note_revision == VideoNote.revision,
        NoteChunk.embed_model == model,
    )
    any_chunk = exists().where(
        NoteChunk.user_id == VideoNote.user_id, NoteChunk.video_id == VideoNote.video_id
    )
    has_text = func.btrim(_TEXT, " \n\t\r") != ""
    return and_(VideoNote.user_id == user_id, ~current, or_(has_text, any_chunk))


async def stale_notes(
    db: AsyncSession, user_id: uuid.UUID, model: str, limit: int
) -> list[VideoNote]:
    rows = await db.execute(
        select(VideoNote)
        .where(_stale(user_id, model))
        .order_by(VideoNote.updated_at.desc())
        .limit(limit)
    )
    return list(rows.scalars())


async def count_stale(db: AsyncSession, user_id: uuid.UUID, model: str) -> int:
    return int(
        (
            await db.execute(
                select(func.count()).select_from(VideoNote).where(_stale(user_id, model))
            )
        ).scalar_one()
    )


async def replace_chunks(
    db: AsyncSession,
    user_id: uuid.UUID,
    video_id: uuid.UUID,
    *,
    revision: int,
    model: str,
    texts: list[str],
    vectors: list[list[float]],
) -> None:
    await db.execute(
        delete(NoteChunk).where(NoteChunk.user_id == user_id, NoteChunk.video_id == video_id)
    )
    db.add_all(
        NoteChunk(
            user_id=user_id,
            video_id=video_id,
            chunk_index=i,
            text=text,
            note_revision=revision,
            embed_model=model,
            embedding=vector,
        )
        for i, (text, vector) in enumerate(zip(texts, vectors, strict=True))
    )
    await db.flush()


async def search_chunks(
    db: AsyncSession, user_id: uuid.UUID, model: str, vector: list[float], limit: int
) -> list[tuple[NoteChunk, Video, float]]:
    """The user's nearest chunks by cosine similarity (1 = identical direction)."""
    distance: ColumnElement[float] = NoteChunk.embedding.cosine_distance(vector)
    rows = await db.execute(
        select(NoteChunk, Video, distance)
        .join(Video, Video.id == NoteChunk.video_id)
        .where(NoteChunk.user_id == user_id, NoteChunk.embed_model == model)
        .order_by(distance)
        .limit(limit)
    )
    return [(row[0], row[1], 1.0 - float(row[2])) for row in rows.all()]
