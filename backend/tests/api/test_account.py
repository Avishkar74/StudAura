"""Download my data and delete my account."""

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import LearningPath, User, Video, VideoNote
from tests.api.helpers import Actor, add_video, create

VIDEOS = "/api/v1/videos"


async def note(client: httpx.AsyncClient, who: Actor, video: Video, body: str) -> None:
    resp = await client.put(f"{VIDEOS}/{video.id}/notes", json={"body": body}, headers=who.h)
    assert resp.status_code == 200, resp.text


async def test_export_has_my_data_only(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, bob: Actor
) -> None:
    path = await create(auth_client, alice, "Algorithms")
    video = await add_video(session, path["id"], 1)
    await note(auth_client, alice, video, "<p>alice secret</p>")
    bobs = await create(auth_client, bob, "Bob path")
    await note(auth_client, bob, await add_video(session, bobs["id"], 2), "<p>bob secret</p>")

    resp = await auth_client.get("/api/v1/me/export", headers=alice.h)
    assert resp.status_code == 200
    assert "attachment" in resp.headers["content-disposition"]
    data = resp.json()
    assert data["profile"]["email"] == alice.email
    assert [p["title"] for p in data["learning_paths"]] == ["Algorithms"]
    assert [n["body"] for n in data["notes"]] == ["<p>alice secret</p>"]
    assert data["path_videos"][0]["youtube_video_id"] == video.youtube_video_id
    assert "bob" not in resp.text


async def test_delete_erases_my_data_and_keeps_others(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, bob: Actor
) -> None:
    path = await create(auth_client, alice)
    video = await add_video(session, path["id"], 1)
    await note(auth_client, alice, video, "<p>gone</p>")
    await create(auth_client, bob, "stays")

    assert (await auth_client.delete("/api/v1/me", headers=alice.h)).status_code == 204

    assert await session.get(User, alice.id) is None
    count = select(func.count()).select_from(VideoNote).where(VideoNote.user_id == alice.id)
    assert (await session.execute(count)).scalar_one() == 0
    titles = (await session.scalars(select(LearningPath.title))).all()
    assert titles == ["stays"]
    assert await session.get(Video, video.id) is not None  # shared metadata stays
