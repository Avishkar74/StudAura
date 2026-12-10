"""What the agent may change, and how.

Big changes (a new learning path, videos added to a path, the daily goal) are *proposed*: a
validated payload plus a summary built here, from that payload, so the confirmation card cannot
say something different from what will happen. Small, reversible ones (memories; the revision
plan in `ai_learning`) are applied at once, logged in the activity feed and can be undone.
"""

import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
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
from app.services import ai_learning, revision_actions
from app.services import goals as goal_rules
from app.services.video_import import import_video

YOUTUBE_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
MAX_PATH_VIDEOS = 15


class AddVideosArgs(BaseModel):
    path_id: uuid.UUID
    youtube_video_ids: list[str] = Field(min_length=1, max_length=MAX_PATH_VIDEOS)

    @field_validator("youtube_video_ids")
    @classmethod
    def _ids(cls, value: list[str]) -> list[str]:
        if not all(YOUTUBE_ID.match(v) for v in value):
            raise ValueError("youtube_video_ids must be 11-character YouTube ids from find_videos")
        return list(dict.fromkeys(value))


class GoalArgs(BaseModel):
    minutes: int = Field(ge=1, le=MAX_DAILY_TARGET_MINUTES)


class RememberArgs(BaseModel):
    fact: str = Field(min_length=1, max_length=300)
    kind: Literal["goal", "pace", "preference"] = "preference"


class ExecutionError(Exception):
    """The action could not be carried out; the message is safe to show the student."""


async def propose_add_videos(
    db: AsyncSession, youtube: YouTubeClient, user_id: uuid.UUID, args: AddVideosArgs
) -> AiAction:
    path = await paths_repo.get_path(db, user_id, args.path_id)
    if path is None:
        raise ExecutionError("That learning path doesn't exist.")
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
        "add_videos",
        {"path_id": str(path.id), "path_title": path.title, "videos": videos},
        f"Add {len(videos)} video(s) to “{path.title}”: {shown}",
        reason="Picked by find_videos for this path.",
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


async def remember_now(db: AsyncSession, user_id: uuid.UUID, args: RememberArgs) -> AiAction:
    """Save a memory at once (it is visible, deletable and undoable from the activity feed)."""
    fact = " ".join(args.fact.split())
    if await ai_repo.count_memories(db, user_id) >= ai_repo.MAX_MEMORIES:
        raise ExecutionError("The memory list is full. Ask the student to delete something first.")
    memory = await ai_repo.add_memory(db, user_id, fact, args.kind)
    return await ai_repo.add_action(
        db,
        user_id,
        "remember",
        {"memory_id": str(memory.id), "fact": fact, "kind": args.kind},
        f"Remembered: “{fact}”",
        reason="You told me this, and it shapes future plans.",
        status="applied",
        result="Saved.",
    )


UNDOABLE = frozenset({"remember", "plan_revision"})


async def undo(db: AsyncSession, user_id: uuid.UUID, action: AiAction) -> str:
    """Reverse an applied action. The caller has claimed it and commits."""
    if action.kind == "remember":
        await ai_repo.delete_memory(db, user_id, uuid.UUID(action.payload["memory_id"]))
        return "Forgotten."
    if action.kind == "plan_revision":
        await ai_learning.undo_plan(db, user_id, action.payload)
        return "Your revision queue is back as it was."
    raise ExecutionError("That can't be undone.")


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
        path.roadmap = payload.get("roadmap")
        added = await _import_all(db, youtube, user_id, path.id, payload["videos"])
        if added == 0 and not path.roadmap:
            raise ExecutionError("None of the videos could be added, so nothing was created.")
        if payload.get("goal"):
            await ai_learning.remember_auto(db, user_id, "goal", f"Goal: {payload['goal']}")
        return f"Created “{path.title}” with {added} of {len(payload['videos'])} videos."

    if action.kind == "add_videos":
        path_id = uuid.UUID(payload["path_id"])
        if await paths_repo.get_path(db, user_id, path_id) is None:
            raise ExecutionError("That learning path no longer exists.")
        added = await _import_all(db, youtube, user_id, path_id, payload["videos"])
        if added == 0:
            raise ExecutionError("None of the videos could be added.")
        return f"Added {added} of {len(payload['videos'])} videos to “{payload['path_title']}”."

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

    raise ExecutionError("Unknown action.")


async def _import_all(
    db: AsyncSession,
    youtube: YouTubeClient,
    user_id: uuid.UUID,
    path_id: uuid.UUID,
    videos: list[dict[str, str]],
) -> int:
    added = 0
    for video in videos:
        try:
            result = await import_video(
                db,
                youtube,
                user_id=user_id,
                path_id=path_id,
                youtube_video_id=video["youtube_video_id"],
            )
        except YouTubeError:
            continue
        added += result.status == "added"
    return added
