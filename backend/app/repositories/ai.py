"""AI data access. Every function filters by `user_id` (CLAUDE.md rule 1)."""

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import ColumnElement, and_, delete, exists, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    AiAction,
    AiMemory,
    LearningGoal,
    NoteChunk,
    RevisionItem,
    User,
    Video,
    VideoNote,
    VideoProgress,
    ViewingSession,
)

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
        await clear_assistant_data(db, user_id)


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


# --- Assistant actions (proposals) and memories -------------------------------------------

MAX_MEMORIES = 50


async def add_action(
    db: AsyncSession, user_id: uuid.UUID, kind: str, payload: dict[str, Any], summary: str
) -> AiAction:
    action = AiAction(user_id=user_id, kind=kind, payload=payload, summary=summary)
    db.add(action)
    await db.flush()
    await db.refresh(action)  # server defaults (status, created_at)
    return action


async def list_actions(db: AsyncSession, user_id: uuid.UUID, limit: int = 50) -> list[AiAction]:
    rows = await db.execute(
        select(AiAction)
        .where(AiAction.user_id == user_id)
        .order_by(AiAction.created_at.desc(), AiAction.id)
        .limit(limit)
    )
    return list(rows.scalars())


async def get_action(db: AsyncSession, user_id: uuid.UUID, action_id: uuid.UUID) -> AiAction | None:
    return (
        await db.execute(
            select(AiAction).where(AiAction.id == action_id, AiAction.user_id == user_id)
        )
    ).scalar_one_or_none()


async def claim_action(
    db: AsyncSession, user_id: uuid.UUID, action_id: uuid.UUID, status: str
) -> AiAction | None:
    """Move a pending action to `status`. None when it is missing, not the user's, or not pending.

    The conditional UPDATE is what makes confirming twice (a double click, two tabs) safe: only
    one request wins the claim.
    """
    return (
        await db.execute(
            update(AiAction)
            .where(
                AiAction.id == action_id,
                AiAction.user_id == user_id,
                AiAction.status == "pending",
            )
            .values(status=status, resolved_at=func.now())
            .returning(AiAction),
            execution_options={"populate_existing": True},
        )
    ).scalar_one_or_none()


async def finish_action(
    db: AsyncSession, user_id: uuid.UUID, action_id: uuid.UUID, status: str, result: str
) -> None:
    await db.execute(
        update(AiAction)
        .where(AiAction.id == action_id, AiAction.user_id == user_id)
        .values(status=status, result=result, resolved_at=func.now())
    )


async def list_memories(
    db: AsyncSession, user_id: uuid.UUID, limit: int = MAX_MEMORIES
) -> list[AiMemory]:
    rows = await db.execute(
        select(AiMemory)
        .where(AiMemory.user_id == user_id)
        .order_by(AiMemory.created_at, AiMemory.id)
        .limit(limit)
    )
    return list(rows.scalars())


async def count_memories(db: AsyncSession, user_id: uuid.UUID) -> int:
    return int(
        (
            await db.execute(
                select(func.count()).select_from(AiMemory).where(AiMemory.user_id == user_id)
            )
        ).scalar_one()
    )


async def add_memory(db: AsyncSession, user_id: uuid.UUID, text: str) -> None:
    db.add(AiMemory(user_id=user_id, text=text))
    await db.flush()


async def delete_memory(db: AsyncSession, user_id: uuid.UUID, memory_id: uuid.UUID) -> bool:
    result = await db.execute(
        delete(AiMemory).where(AiMemory.id == memory_id, AiMemory.user_id == user_id)
    )
    return (result.rowcount or 0) > 0  # type: ignore[attr-defined]


async def clear_assistant_data(db: AsyncSession, user_id: uuid.UUID) -> None:
    """Opting out removes everything the assistant stored about the student."""
    await db.execute(delete(AiMemory).where(AiMemory.user_id == user_id))
    await db.execute(delete(AiAction).where(AiAction.user_id == user_id))


# --- Weekly review facts -------------------------------------------------------------------


async def weekly_facts(
    db: AsyncSession, user_id: uuid.UUID, since: datetime, today: date
) -> dict[str, Any]:
    """Counts and titles from the user's own last seven days (no other user's data)."""
    completed = (
        (
            await db.execute(
                select(Video.title)
                .join(VideoProgress, VideoProgress.video_id == Video.id)
                .where(VideoProgress.user_id == user_id, VideoProgress.ever_completed_at >= since)
                .order_by(VideoProgress.ever_completed_at.desc())
                .limit(10)
            )
        )
        .scalars()
        .all()
    )
    watched = (
        await db.execute(
            select(func.coalesce(func.sum(ViewingSession.watched_seconds), 0)).where(
                ViewingSession.user_id == user_id, ViewingSession.started_at >= since
            )
        )
    ).scalar_one()
    notes = (
        await db.execute(
            select(Video.title, VideoNote.body)
            .join(Video, Video.id == VideoNote.video_id)
            .where(VideoNote.user_id == user_id, VideoNote.updated_at >= since)
            .order_by(VideoNote.updated_at.desc())
            .limit(6)
        )
    ).all()
    due = (
        await db.execute(
            select(func.count())
            .select_from(RevisionItem)
            .where(
                RevisionItem.user_id == user_id,
                RevisionItem.active.is_(True),
                RevisionItem.due_at <= today,
            )
        )
    ).scalar_one()
    goal = (
        await db.execute(
            select(LearningGoal.daily_target_minutes).where(LearningGoal.user_id == user_id)
        )
    ).scalar_one_or_none()
    return {
        "completed_titles": list(completed),
        "watched_minutes": int(watched) // 60,
        "daily_goal_minutes": goal,
        "revisions_due": int(due),
        "notes": [(title, body) for title, body in notes],
    }
