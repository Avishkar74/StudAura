"""Flag a video for revision (shared by the API and the assistant's confirmed actions)."""

import uuid
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import RevisionItem
from app.repositories import progress as progress_repo
from app.repositories import revisions as revisions_repo
from app.services import goals as goal_rules
from app.services import progress as progress_rules
from app.services import revisions as revision_rules


class InvalidDueDateError(Exception):
    """The requested due date is in the past or too far ahead; the message is safe to show."""


async def flag_for_revision(
    db: AsyncSession,
    user_id: uuid.UUID,
    video_id: uuid.UUID,
    *,
    due_at: date | None,
    tz: ZoneInfo,
    now: datetime,
) -> tuple[RevisionItem, bool]:
    """Put the video in the queue (or move its due date) and mark it Needs Revision.

    Returns the item and whether it was already queued. The caller commits.
    """
    today = goal_rules.today_in(tz, now)
    if due_at is not None:
        problem = revision_rules.due_date_problem(due_at, today)
        if problem:
            raise InvalidDueDateError(problem)
        item, existed = await revisions_repo.set_due(db, user_id, video_id, due_at)
    else:
        existing = await revisions_repo.get_active(db, user_id, video_id)
        due = existing.due_at if existing else revision_rules.default_due_date(tz, now)
        item = await revisions_repo.ensure_active(db, user_id, video_id, due)
        existed = existing is not None

    current = await progress_repo.get_progress(db, user_id, video_id)
    status, ever_completed_at = progress_rules.apply_manual_status(
        current.learning_status if current else "NOT_STARTED",
        current.ever_completed_at if current else None,
        "NEEDS_REVISION",
        now,
    )
    await progress_repo.upsert_progress(
        db,
        user_id,
        video_id,
        last_position_seconds=current.last_position_seconds if current else 0.0,
        learning_status=status,
        ever_completed_at=ever_completed_at,
        last_watched_at=current.last_watched_at if current else None,
    )
    return item, existed
