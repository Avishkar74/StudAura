"""Platform-wide reporting for admins.

The one deliberate exception to "every query filters by user_id" (CLAUDE.md rule 1): these
queries span all users, so only routes guarded by `require_admin` may call them. They return
counts and account fields, never the content users wrote or watched.

Days and "last 7 days" are UTC. "Active" means at least one viewing session with watched time.
"""

from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy import Date, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql import ColumnElement

from app.models import LearningPath, User, Video, VideoNote, VideoProgress, ViewingSession

SERIES_DAYS = 14


def _utc_day(column: Any) -> ColumnElement[date]:
    return cast(func.timezone("UTC", column), Date)


async def overview(db: AsyncSession, now: datetime) -> dict[str, Any]:
    today = now.astimezone(UTC).date()
    first_day = today - timedelta(days=SERIES_DAYS - 1)
    series_start = datetime.combine(first_day, time.min, UTC)
    week_start = datetime.combine(today - timedelta(days=6), time.min, UTC)
    watched = func.coalesce(func.sum(ViewingSession.watched_seconds), 0)
    played = ViewingSession.watched_seconds > 0

    async def one(stmt: Any) -> int:
        return int((await db.execute(stmt)).scalar_one())

    def count(model: Any, *where: Any) -> Any:
        return select(func.count()).select_from(model).where(*where)

    signup_day = _utc_day(User.created_at)
    signup_rows = await db.execute(
        select(signup_day, func.count()).where(User.created_at >= series_start).group_by(signup_day)
    )
    signups: dict[date, int] = {row[0]: row[1] for row in signup_rows}

    watch_day = _utc_day(ViewingSession.started_at)
    activity_rows = await db.execute(
        select(watch_day, func.count(ViewingSession.user_id.distinct()), watched)
        .where(ViewingSession.started_at >= series_start, played)
        .group_by(watch_day)
    )
    activity: dict[date, tuple[int, int]] = {row[0]: (row[1], row[2]) for row in activity_rows}

    daily = []
    for offset in range(SERIES_DAYS):
        day = first_day + timedelta(days=offset)
        users, seconds = activity.get(day, (0, 0))
        daily.append(
            {
                "date": day,
                "signups": signups.get(day, 0),
                "active_users": users,
                "watched_seconds": int(seconds),
            }
        )

    return {
        "total_users": await one(count(User)),
        "new_users_7d": await one(count(User, User.created_at >= week_start)),
        "active_users_7d": await one(
            select(func.count(ViewingSession.user_id.distinct())).where(
                ViewingSession.started_at >= week_start, played
            )
        ),
        "learning_paths": await one(count(LearningPath)),
        "videos": await one(count(Video)),
        "notes": await one(count(VideoNote, VideoNote.body != "")),
        "completed_videos": await one(
            count(VideoProgress, VideoProgress.ever_completed_at.is_not(None))
        ),
        "watched_seconds_total": await one(select(watched)),
        "watched_seconds_7d": await one(
            select(watched).where(ViewingSession.started_at >= week_start)
        ),
        "daily": daily,
    }


async def list_users(
    db: AsyncSession, query: str | None, limit: int, offset: int
) -> tuple[int, list[dict[str, Any]]]:
    """Newest accounts first, optionally filtered by a substring of email or name."""
    where: list[ColumnElement[bool]] = []
    if query:
        where.append(
            User.email.icontains(query, autoescape=True)
            | User.display_name.icontains(query, autoescape=True)
        )
    total = (await db.execute(select(func.count()).select_from(User).where(*where))).scalar_one()

    paths = select(func.count()).where(LearningPath.user_id == User.id).scalar_subquery()
    notes = (
        select(func.count())
        .where(VideoNote.user_id == User.id, VideoNote.body != "")
        .scalar_subquery()
    )
    watched = (
        select(func.coalesce(func.sum(ViewingSession.watched_seconds), 0))
        .where(ViewingSession.user_id == User.id)
        .scalar_subquery()
    )
    last_active = (
        select(func.max(VideoProgress.last_watched_at))
        .where(VideoProgress.user_id == User.id)
        .scalar_subquery()
    )
    rows = await db.execute(
        select(
            User.id,
            User.email,
            User.display_name,
            User.created_at,
            paths.label("learning_paths"),
            notes.label("notes"),
            watched.label("watched_seconds"),
            last_active.label("last_active_at"),
        )
        .where(*where)
        .order_by(User.created_at.desc(), User.id)
        .limit(limit)
        .offset(offset)
    )
    return total, [dict(row) for row in rows.mappings()]
