"""AI data access. Every function filters by `user_id` (CLAUDE.md rule 1)."""

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import ColumnElement, and_, delete, exists, func, or_, select, union, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    AiAction,
    AiConversation,
    AiMemory,
    AiMessage,
    AiUsage,
    AiWeeklyReview,
    LearningGoal,
    LearningPath,
    LearningPathVideo,
    NoteChunk,
    QuizAttempt,
    RevisionItem,
    SavedVideo,
    User,
    Video,
    VideoEmbedding,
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
    db: AsyncSession,
    user_id: uuid.UUID,
    kind: str,
    payload: dict[str, Any],
    summary: str,
    *,
    reason: str | None = None,
    status: str = "pending",
    result: str | None = None,
) -> AiAction:
    action = AiAction(
        user_id=user_id,
        kind=kind,
        payload=payload,
        summary=summary,
        reason=reason,
        status=status,
        result=result,
        resolved_at=func.now() if status != "pending" else None,
    )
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


async def claim_applied(
    db: AsyncSession, user_id: uuid.UUID, action_id: uuid.UUID
) -> AiAction | None:
    """Move an applied action to `undone`; None when missing, not the user's, or not applied."""
    return (
        await db.execute(
            update(AiAction)
            .where(
                AiAction.id == action_id,
                AiAction.user_id == user_id,
                AiAction.status == "applied",
            )
            .values(status="undone", resolved_at=func.now())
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


async def add_memory(
    db: AsyncSession, user_id: uuid.UUID, text: str, kind: str = "preference"
) -> AiMemory:
    """Save a memory; an identical one (same kind, same text ignoring case) is reused."""
    existing = (
        await db.execute(
            select(AiMemory).where(
                AiMemory.user_id == user_id,
                AiMemory.kind == kind,
                func.lower(AiMemory.text) == text.lower(),
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return existing
    memory = AiMemory(user_id=user_id, text=text, kind=kind)
    db.add(memory)
    await db.flush()
    await db.refresh(memory)
    return memory


async def prune_memories(db: AsyncSession, user_id: uuid.UUID, kind: str, keep: int) -> None:
    """Keep only the newest `keep` memories of an automatic kind (sessions, weak topics)."""
    newest = (
        select(AiMemory.id)
        .where(AiMemory.user_id == user_id, AiMemory.kind == kind)
        .order_by(AiMemory.created_at.desc(), AiMemory.id.desc())
        .limit(keep)
    )
    await db.execute(
        delete(AiMemory).where(
            AiMemory.user_id == user_id, AiMemory.kind == kind, AiMemory.id.not_in(newest)
        )
    )


async def unembedded_memories(db: AsyncSession, user_id: uuid.UUID, model: str) -> list[AiMemory]:
    rows = await db.execute(
        select(AiMemory).where(
            AiMemory.user_id == user_id,
            or_(AiMemory.embedding.is_(None), AiMemory.embed_model != model),
        )
    )
    return list(rows.scalars())


async def relevant_memories(
    db: AsyncSession, user_id: uuid.UUID, model: str, vector: list[float], limit: int
) -> list[AiMemory]:
    """The user's memories closest to `vector`, plus every goal and pace memory."""
    distance: ColumnElement[float] = AiMemory.embedding.cosine_distance(vector)
    nearest = await db.execute(
        select(AiMemory)
        .where(
            AiMemory.user_id == user_id,
            AiMemory.embed_model == model,
            AiMemory.kind.not_in(("goal", "pace")),
        )
        .order_by(distance)
        .limit(limit)
    )
    always = await db.execute(
        select(AiMemory)
        .where(AiMemory.user_id == user_id, AiMemory.kind.in_(("goal", "pace")))
        .order_by(AiMemory.created_at.desc())
        .limit(5)
    )
    return [*always.scalars(), *nearest.scalars()]


async def delete_memory(db: AsyncSession, user_id: uuid.UUID, memory_id: uuid.UUID) -> bool:
    result = await db.execute(
        delete(AiMemory).where(AiMemory.id == memory_id, AiMemory.user_id == user_id)
    )
    return (result.rowcount or 0) > 0  # type: ignore[attr-defined]


async def clear_assistant_data(db: AsyncSession, user_id: uuid.UUID) -> None:
    """Opting out removes everything the assistant stored about the student."""
    for model in (AiMemory, AiAction, AiConversation, AiWeeklyReview, QuizAttempt):
        await db.execute(delete(model).where(model.user_id == user_id))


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


# --- Daily usage cap -----------------------------------------------------------------------


async def bump_usage(db: AsyncSession, user_id: uuid.UUID, day: date) -> int:
    """Count one model call for the user today and return today's total (atomic upsert)."""
    stmt = (
        insert(AiUsage)
        .values(user_id=user_id, day=day, count=1)
        .on_conflict_do_update(
            index_elements=[AiUsage.user_id, AiUsage.day], set_={"count": AiUsage.count + 1}
        )
        .returning(AiUsage.count)
    )
    return int((await db.execute(stmt)).scalar_one())


# --- Conversations -------------------------------------------------------------------------


async def create_conversation(db: AsyncSession, user_id: uuid.UUID, title: str) -> AiConversation:
    conversation = AiConversation(user_id=user_id, title=title)
    db.add(conversation)
    await db.flush()
    await db.refresh(conversation)
    return conversation


async def get_conversation(
    db: AsyncSession, user_id: uuid.UUID, conversation_id: uuid.UUID
) -> AiConversation | None:
    return (
        await db.execute(
            select(AiConversation).where(
                AiConversation.id == conversation_id, AiConversation.user_id == user_id
            )
        )
    ).scalar_one_or_none()


async def list_conversations(
    db: AsyncSession, user_id: uuid.UUID, limit: int = 30
) -> list[AiConversation]:
    rows = await db.execute(
        select(AiConversation)
        .where(AiConversation.user_id == user_id)
        .order_by(AiConversation.updated_at.desc(), AiConversation.id)
        .limit(limit)
    )
    return list(rows.scalars())


async def delete_conversation(
    db: AsyncSession, user_id: uuid.UUID, conversation_id: uuid.UUID
) -> bool:
    result = await db.execute(
        delete(AiConversation).where(
            AiConversation.id == conversation_id, AiConversation.user_id == user_id
        )
    )
    return (result.rowcount or 0) > 0  # type: ignore[attr-defined]


async def list_messages(
    db: AsyncSession, user_id: uuid.UUID, conversation_id: uuid.UUID, limit: int = 200
) -> list[AiMessage]:
    rows = await db.execute(
        select(AiMessage)
        .where(AiMessage.conversation_id == conversation_id, AiMessage.user_id == user_id)
        .order_by(AiMessage.created_at, AiMessage.id)
        .limit(limit)
    )
    return list(rows.scalars())


async def add_message(
    db: AsyncSession,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    role: str,
    content: str,
    extra: dict[str, Any] | None = None,
) -> None:
    db.add(
        AiMessage(
            conversation_id=conversation_id,
            user_id=user_id,
            role=role,
            content=content,
            extra=extra,
            created_at=func.clock_timestamp(),  # keeps order within one transaction
        )
    )
    await db.execute(
        update(AiConversation)
        .where(AiConversation.id == conversation_id, AiConversation.user_id == user_id)
        .values(updated_at=func.now())
    )
    await db.flush()


# --- Weekly review cache -------------------------------------------------------------------


async def get_weekly_review(
    db: AsyncSession, user_id: uuid.UUID, week_start: date
) -> dict[str, Any] | None:
    return (
        await db.execute(
            select(AiWeeklyReview.payload).where(
                AiWeeklyReview.user_id == user_id, AiWeeklyReview.week_start == week_start
            )
        )
    ).scalar_one_or_none()


async def save_weekly_review(
    db: AsyncSession, user_id: uuid.UUID, week_start: date, payload: dict[str, Any]
) -> None:
    await db.execute(
        insert(AiWeeklyReview)
        .values(user_id=user_id, week_start=week_start, payload=payload)
        .on_conflict_do_update(
            index_elements=[AiWeeklyReview.user_id, AiWeeklyReview.week_start],
            set_={"payload": payload, "created_at": func.now()},
        )
    )


# --- Quizzes -------------------------------------------------------------------------------


async def add_quiz(db: AsyncSession, quiz: QuizAttempt) -> QuizAttempt:
    db.add(quiz)
    await db.flush()
    await db.refresh(quiz)
    return quiz


async def get_quiz(db: AsyncSession, user_id: uuid.UUID, quiz_id: uuid.UUID) -> QuizAttempt | None:
    return (
        await db.execute(
            select(QuizAttempt).where(QuizAttempt.id == quiz_id, QuizAttempt.user_id == user_id)
        )
    ).scalar_one_or_none()


async def answered_quizzes(db: AsyncSession, user_id: uuid.UUID) -> list[QuizAttempt]:
    rows = await db.execute(
        select(QuizAttempt)
        .where(QuizAttempt.user_id == user_id, QuizAttempt.answered_at.is_not(None))
        .order_by(QuizAttempt.answered_at.desc())
        .limit(200)
    )
    return list(rows.scalars())


# --- The user's library (for library-first video search and revision planning) -------------


def library_video_ids(user_id: uuid.UUID):  # type: ignore[no-untyped-def]
    """Ids of every video the user has a relationship with: in a path, saved, watched, noted."""
    return union(
        select(LearningPathVideo.video_id)
        .join(LearningPath, LearningPath.id == LearningPathVideo.learning_path_id)
        .where(LearningPath.user_id == user_id),
        select(SavedVideo.video_id).where(SavedVideo.user_id == user_id),
        select(VideoProgress.video_id).where(VideoProgress.user_id == user_id),
        select(VideoNote.video_id).where(VideoNote.user_id == user_id),
    )


async def unembedded_library_videos(
    db: AsyncSession, user_id: uuid.UUID, model: str, limit: int
) -> list[Video]:
    embedded = exists().where(
        VideoEmbedding.video_id == Video.id, VideoEmbedding.embed_model == model
    )
    rows = await db.execute(
        select(Video).where(Video.id.in_(library_video_ids(user_id)), ~embedded).limit(limit)
    )
    return list(rows.scalars())


async def save_video_embeddings(
    db: AsyncSession, model: str, items: list[tuple[uuid.UUID, list[float]]]
) -> None:
    for video_id, vector in items:
        await db.execute(
            insert(VideoEmbedding)
            .values(video_id=video_id, embed_model=model, embedding=vector)
            .on_conflict_do_update(
                index_elements=[VideoEmbedding.video_id],
                set_={"embed_model": model, "embedding": vector, "created_at": func.now()},
            )
        )


async def search_library_videos(
    db: AsyncSession, user_id: uuid.UUID, model: str, vector: list[float], limit: int
) -> list[tuple[Video, float]]:
    """The user's own library videos nearest to `vector` (never anyone else's library)."""
    distance: ColumnElement[float] = VideoEmbedding.embedding.cosine_distance(vector)
    rows = await db.execute(
        select(Video, distance)
        .join(VideoEmbedding, VideoEmbedding.video_id == Video.id)
        .where(
            VideoEmbedding.embed_model == model,
            Video.id.in_(library_video_ids(user_id)),
            Video.availability_state == "available",
        )
        .order_by(distance)
        .limit(limit)
    )
    return [(row[0], 1.0 - float(row[1])) for row in rows.all()]


async def revision_candidates(db: AsyncSession, user_id: uuid.UUID) -> list[dict[str, Any]]:
    """Videos the user has studied, with what spaced repetition needs to schedule them."""
    note_updated = (
        select(VideoNote.updated_at)
        .where(VideoNote.user_id == user_id, VideoNote.video_id == Video.id)
        .scalar_subquery()
    )
    revised = (
        select(func.count())
        .select_from(RevisionItem)
        .where(
            RevisionItem.user_id == user_id,
            RevisionItem.video_id == Video.id,
            RevisionItem.revised_at.is_not(None),
        )
        .scalar_subquery()
    )
    last_revised = (
        select(func.max(RevisionItem.revised_at))
        .where(RevisionItem.user_id == user_id, RevisionItem.video_id == Video.id)
        .scalar_subquery()
    )
    queued = exists().where(
        RevisionItem.user_id == user_id,
        RevisionItem.video_id == Video.id,
        RevisionItem.active.is_(True),
    )
    rows = await db.execute(
        select(
            Video,
            VideoProgress.learning_status,
            VideoProgress.last_watched_at,
            VideoProgress.ever_completed_at,
            note_updated.label("note_updated"),
            revised.label("revised"),
            last_revised.label("last_revised"),
            queued.label("queued"),
        )
        .outerjoin(
            VideoProgress,
            and_(VideoProgress.video_id == Video.id, VideoProgress.user_id == user_id),
        )
        .where(
            Video.id.in_(library_video_ids(user_id)),
            or_(
                VideoProgress.ever_completed_at.is_not(None),
                VideoProgress.learning_status.in_(("IN_PROGRESS", "NEEDS_REVISION")),
                note_updated.is_not(None),
            ),
        )
        .limit(300)
    )
    return [
        {
            "video": r[0],
            "status": r[1] or "NOT_STARTED",
            "last_watched_at": r[2],
            "completed_at": r[3],
            "note_updated": r[4],
            "revised": int(r[5] or 0),
            "last_revised": r[6],
            "queued": bool(r[7]),
        }
        for r in rows.all()
    ]
