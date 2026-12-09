"""Proposals the assistant may make, and what happens when the student confirms one.

The model only ever *proposes*. A proposal is a validated payload plus a summary built here, from
that payload, so the confirmation card cannot say something different from what will happen.
"""

import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.youtube.errors import YouTubeError
from app.integrations.youtube.models import YouTubeClient
from app.models import AiAction
from app.repositories import ai as ai_repo
from app.repositories import goals as goals_repo
from app.repositories import learning_paths as paths_repo
from app.repositories import progress as progress_repo
from app.schemas.goals import MAX_DAILY_TARGET_MINUTES
from app.services import goals as goal_rules
from app.services import revision_actions
from app.services.video_import import import_video

YOUTUBE_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
MAX_PATH_VIDEOS = 15


class PathArgs(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    youtube_video_ids: list[str] = Field(min_length=1, max_length=MAX_PATH_VIDEOS)

    @field_validator("youtube_video_ids")
    @classmethod
    def _ids(cls, value: list[str]) -> list[str]:
        if not all(YOUTUBE_ID.match(v) for v in value):
            raise ValueError("youtube_video_ids must be 11-character YouTube ids from find_videos")
        return list(dict.fromkeys(value))


class RevisionArgs(BaseModel):
    video_id: uuid.UUID
    due_in_days: int = Field(default=1, ge=1, le=365)


class GoalArgs(BaseModel):
    minutes: int = Field(ge=1, le=MAX_DAILY_TARGET_MINUTES)


class RememberArgs(BaseModel):
    fact: str = Field(min_length=1, max_length=300)


class ExecutionError(Exception):
    """The action could not be carried out; the message is safe to show the student."""


async def propose_path(
    db: AsyncSession, youtube: YouTubeClient, user_id: uuid.UUID, args: PathArgs
) -> AiAction:
    try:
        found = await youtube.get_videos(args.youtube_video_ids)
    except YouTubeError:
        raise ExecutionError("I couldn't check those videos right now.") from None
    videos = [
        {"youtube_video_id": i, "title": found[i].title}
        for i in args.youtube_video_ids
        if i in found
    ]
    if not videos:
        raise ExecutionError("None of those videos are available.")
    shown = ", ".join(f"“{v['title']}”" for v in videos[:5]) + (" …" if len(videos) > 5 else "")
    return await ai_repo.add_action(
        db,
        user_id,
        "create_path",
        {"title": args.title, "description": args.description, "videos": videos},
        f"Create the learning path “{args.title}” with {len(videos)} video(s): {shown}",
    )


async def propose_revision(db: AsyncSession, user_id: uuid.UUID, args: RevisionArgs) -> AiAction:
    video = await progress_repo.get_accessible_video(db, user_id, args.video_id)
    if video is None:
        raise ExecutionError("That video isn't in your library.")
    return await ai_repo.add_action(
        db,
        user_id,
        "flag_revision",
        {"video_id": str(video.id), "due_in_days": args.due_in_days},
        f"Add “{video.title}” to your revision queue, due in {args.due_in_days} day(s)",
    )


async def propose_goal(
    db: AsyncSession, user_id: uuid.UUID, args: GoalArgs, timezone: str
) -> AiAction:
    zone = timezone if goal_rules.load_timezone(timezone) else "UTC"
    return await ai_repo.add_action(
        db,
        user_id,
        "set_goal",
        {"minutes": args.minutes, "timezone": zone},
        f"Set your daily goal to {args.minutes} minutes",
    )


async def propose_memory(db: AsyncSession, user_id: uuid.UUID, args: RememberArgs) -> AiAction:
    fact = " ".join(args.fact.split())
    return await ai_repo.add_action(db, user_id, "remember", {"fact": fact}, f"Remember: “{fact}”")


async def execute(
    db: AsyncSession, youtube: YouTubeClient, user_id: uuid.UUID, action: AiAction
) -> str:
    """Carry out a confirmed action. Raises `ExecutionError`; the caller commits or rolls back."""
    payload: dict[str, Any] = action.payload
    if action.kind == "create_path":
        path = await paths_repo.create_path(
            db,
            user_id,
            title=payload["title"],
            description=payload["description"],
            target_date=None,
        )
        added = 0
        for video in payload["videos"]:
            try:
                result = await import_video(
                    db,
                    youtube,
                    user_id=user_id,
                    path_id=path.id,
                    youtube_video_id=video["youtube_video_id"],
                )
            except YouTubeError:
                continue
            added += result.status == "added"
        if added == 0:
            raise ExecutionError("None of the videos could be added, so nothing was created.")
        return f"Created “{path.title}” with {added} of {len(payload['videos'])} videos."

    if action.kind == "flag_revision":
        video_id = uuid.UUID(payload["video_id"])
        if await progress_repo.get_accessible_video(db, user_id, video_id) is None:
            raise ExecutionError("That video is no longer in your library.")
        now = datetime.now(UTC)
        goal = await goals_repo.get_goal(db, user_id)
        tz = goal_rules.load_timezone(goal.timezone) if goal else None
        zone = tz or ZoneInfo("UTC")
        due = goal_rules.today_in(zone, now) + timedelta(days=int(payload["due_in_days"]))
        await revision_actions.flag_for_revision(
            db, user_id, video_id, due_at=due, tz=zone, now=now
        )
        return f"Added to your revision queue, due {due.isoformat()}."

    if action.kind == "set_goal":
        tz_name = payload["timezone"]
        if goal_rules.load_timezone(tz_name) is None:
            raise ExecutionError("That timezone isn't recognised.")
        await goals_repo.upsert_goal(db, user_id, int(payload["minutes"]), tz_name)
        return f"Your daily goal is now {payload['minutes']} minutes."

    if action.kind == "remember":
        if await ai_repo.count_memories(db, user_id) >= ai_repo.MAX_MEMORIES:
            raise ExecutionError("Your memory list is full. Delete something first.")
        await ai_repo.add_memory(db, user_id, payload["fact"])
        return "Saved."

    raise ExecutionError("Unknown action.")
