import json
from typing import Any

from fastapi import APIRouter, Response
from fastapi.encoders import jsonable_encoder
from pgvector.sqlalchemy import Vector
from sqlalchemy import delete, select, update

from app.api.deps import CurrentUser, DbSession
from app.core import user_cache
from app.models import (
    AiAction,
    AiConversation,
    AiMemory,
    AiMessage,
    AiWeeklyReview,
    LearningGoal,
    LearningPath,
    LearningPathVideo,
    QuizAttempt,
    RevisionItem,
    SavedVideo,
    User,
    Video,
    VideoComment,
    VideoNote,
    VideoProgress,
    ViewingSession,
)
from app.schemas.user import UserRead, UserUpdate

router = APIRouter(prefix="/api/v1", tags=["me"])


@router.get("/me", response_model=UserRead)
async def read_me(user: CurrentUser) -> UserRead:
    """The authenticated user's profile."""
    return UserRead.model_validate(user)


@router.patch("/me", response_model=UserRead)
async def update_me(body: UserUpdate, user: CurrentUser, db: DbSession) -> UserRead:
    """Change the caller's display name. The id always comes from the verified token."""
    row = (
        await db.execute(
            update(User)
            .where(User.id == user.id)
            .values(display_name=body.display_name)
            .returning(User)
        )
    ).scalar_one()
    await db.commit()
    user_cache.forget(user.id)
    return UserRead.model_validate(row)


# Everything the student made. Embeddings and usage counters are derived data and left out.
EXPORTED: dict[str, Any] = {
    "learning_paths": LearningPath,
    "notes": VideoNote,
    "comments": VideoComment,
    "progress": VideoProgress,
    "viewing_sessions": ViewingSession,
    "revisions": RevisionItem,
    "saved_videos": SavedVideo,
    "daily_goal": LearningGoal,
    "ai_memories": AiMemory,
    "ai_activity": AiAction,
    "ai_conversations": AiConversation,
    "ai_messages": AiMessage,
    "ai_weekly_reviews": AiWeeklyReview,
    "quizzes": QuizAttempt,
}


def _row(obj: Any) -> dict[str, Any]:
    return {
        c.key: getattr(obj, c.key)
        for c in obj.__table__.columns
        if not isinstance(c.type, Vector) and c.key != "user_id"
    }


@router.get("/me/export")
async def export_me(user: CurrentUser, db: DbSession) -> Response:
    """Download everything the caller has stored, as one JSON file."""
    data: dict[str, Any] = {"profile": _row(user)}
    for name, model in EXPORTED.items():
        rows: Any = await db.scalars(select(model).where(model.user_id == user.id))
        data[name] = [_row(r) for r in rows]
    path_ids = [p["id"] for p in data["learning_paths"]]
    links = (
        await db.execute(
            select(LearningPathVideo, Video)
            .join(Video, Video.id == LearningPathVideo.video_id)
            .where(LearningPathVideo.learning_path_id.in_(path_ids))
            .order_by(LearningPathVideo.learning_path_id, LearningPathVideo.position)
        )
    ).all()
    data["path_videos"] = [
        {**_row(link), "youtube_video_id": v.youtube_video_id, "title": v.title}
        for link, v in links
    ]
    return Response(
        content=json.dumps(jsonable_encoder(data), indent=2),
        media_type="application/json",
        headers={"Content-Disposition": 'attachment; filename="studaura-export.json"'},
    )


@router.delete("/me", status_code=204)
async def delete_me(user: CurrentUser, db: DbSession) -> Response:
    """Erase the caller's account data: paths, notes, progress, AI data, everything.

    Every user-owned table cascades from users. Shared video metadata stays. The sign-in account
    itself is removed by the client right after (Supabase `delete_my_account`).
    """
    await db.execute(delete(User).where(User.id == user.id))
    await db.commit()
    user_cache.forget(user.id)
    return Response(status_code=204)
