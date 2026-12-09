import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import LearningPath, User, Video, VideoNote, VideoProgress, ViewingSession
from tests.api.helpers import TokenFactory

OVERVIEW = "/api/v1/admin/overview"
USERS = "/api/v1/admin/users"


@pytest.fixture
def admin(make_token: TokenFactory) -> dict[str, str]:
    token = make_token(email="root@example.test", app_metadata={"role": "admin"})
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize("url", [OVERVIEW, USERS])
async def test_anonymous_is_401(auth_client: httpx.AsyncClient, url: str) -> None:
    assert (await auth_client.get(url)).status_code == 401


@pytest.mark.parametrize("url", [OVERVIEW, USERS])
@pytest.mark.parametrize(
    "claims",
    [
        {},
        {"app_metadata": {"role": "student"}},
        {"app_metadata": "admin"},
        # A user can write their own user_metadata, so it must never grant anything.
        {"user_metadata": {"role": "admin"}},
    ],
)
async def test_non_admin_is_403(
    auth_client: httpx.AsyncClient, make_token: TokenFactory, url: str, claims: dict[str, Any]
) -> None:
    resp = await auth_client.get(url, headers={"Authorization": f"Bearer {make_token(**claims)}"})
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "FORBIDDEN"


async def seed(session: AsyncSession) -> User:
    now = datetime.now(UTC)
    user = User(id=uuid.uuid4(), email="ada_1@example.test", display_name="Ada")
    old = User(id=uuid.uuid4(), email="old@example.test", created_at=now - timedelta(days=60))
    video = Video(youtube_video_id=uuid.uuid4().hex[:11], title="Secret title")
    session.add_all([user, old, video])
    await session.flush()
    session.add_all(
        [
            LearningPath(user_id=user.id, title="Private path"),
            VideoNote(user_id=user.id, video_id=video.id, body="private note text"),
            VideoProgress(
                user_id=user.id, video_id=video.id, ever_completed_at=now, last_watched_at=now
            ),
            ViewingSession(
                user_id=user.id,
                video_id=video.id,
                started_at=now,
                watched_seconds=120,
                idempotency_key="admin-a",
            ),
            ViewingSession(
                user_id=old.id,
                video_id=video.id,
                started_at=now - timedelta(days=30),
                watched_seconds=60,
                idempotency_key="admin-b",
            ),
        ]
    )
    await session.flush()
    return user


async def test_overview_totals_and_series(
    auth_client: httpx.AsyncClient, session: AsyncSession, admin: dict[str, str]
) -> None:
    await seed(session)
    body = (await auth_client.get(OVERVIEW, headers=admin)).json()
    # The admin's own row is created by this request, hence 3 users and 2 new ones.
    assert (body["total_users"], body["new_users_7d"], body["active_users_7d"]) == (3, 2, 1)
    assert (body["learning_paths"], body["videos"], body["notes"]) == (1, 1, 1)
    assert body["completed_videos"] == 1
    assert (body["watched_seconds_total"], body["watched_seconds_7d"]) == (180, 120)
    assert len(body["daily"]) == 14
    today = body["daily"][-1]
    assert (today["signups"], today["active_users"], today["watched_seconds"]) == (2, 1, 120)
    assert body["daily"][0]["watched_seconds"] == 0


async def test_users_list_counts_search_and_paging(
    auth_client: httpx.AsyncClient, session: AsyncSession, admin: dict[str, str]
) -> None:
    user = await seed(session)
    resp = await auth_client.get(USERS, params={"q": " ADA_1 "}, headers=admin)
    body = resp.json()
    assert body["total"] == 1
    row = body["items"][0]
    assert row["id"] == str(user.id)
    assert (row["learning_paths"], row["notes"], row["watched_seconds"]) == (1, 1, 120)
    assert row["last_active_at"] is not None
    assert "private" not in resp.text.lower() and "Secret" not in resp.text

    # "_" and "%" are literal characters, not SQL wildcards.
    for q in ("%", "a_a@"):
        empty = await auth_client.get(USERS, params={"q": q}, headers=admin)
        assert empty.json()["total"] == 0

    paged = (await auth_client.get(USERS, params={"limit": 1, "offset": 2}, headers=admin)).json()
    assert paged["total"] == 3
    assert [r["email"] for r in paged["items"]] == ["old@example.test"]
    too_big = await auth_client.get(USERS, params={"limit": 101}, headers=admin)
    assert too_big.status_code == 422
