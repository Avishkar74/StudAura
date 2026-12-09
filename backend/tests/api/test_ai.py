import uuid
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import _fake_ai_provider
from app.core.settings import settings
from app.integrations.ai.fake import FakeAIProvider
from app.models import NoteChunk, Video
from app.services import ai as ai_service
from tests.api.helpers import Actor
from tests.api.test_notes import make_user, put, video_for

AI = "/api/v1/ai"


@pytest.fixture
def fake_ai(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeAIProvider]:
    monkeypatch.setattr(settings, "AI_ENABLED", True)
    monkeypatch.setattr(settings, "AI_DAILY_LIMIT", 50)
    fake = _fake_ai_provider()
    fake.payload, fake.fail, fake.parse_calls = None, False, []
    ai_service._usage.clear()
    yield fake
    fake.payload, fake.fail = None, False


async def opt_in(client: httpx.AsyncClient, who: Actor, session: AsyncSession) -> None:
    await make_user(session, who)
    resp = await client.put(f"{AI}/consent", json={"opted_in": True}, headers=who.h)
    assert resp.status_code == 200, resp.text


async def note(client: httpx.AsyncClient, session: AsyncSession, who: Actor, body: str) -> Video:
    video = await video_for(client, session, who)
    assert (await put(client, who, video, body)).status_code == 200
    return video


async def ask(client: httpx.AsyncClient, who: Actor, question: str) -> httpx.Response:
    return await client.post(f"{AI}/ask", json={"question": question}, headers=who.h)


async def chunk_count(session: AsyncSession, who: Actor) -> int:
    stmt = select(func.count()).select_from(NoteChunk).where(NoteChunk.user_id == who.id)
    return (await session.execute(stmt)).scalar_one()


# --- Access -------------------------------------------------------------------------------


async def test_requires_authentication(
    auth_client: httpx.AsyncClient, fake_ai: FakeAIProvider
) -> None:
    for method, path in [("GET", "status"), ("PUT", "consent"), ("POST", "ask"), ("POST", "quiz")]:
        resp = await auth_client.request(method, f"{AI}/{path}", json={})
        assert resp.status_code == 401, path


async def test_switched_off_on_the_server(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor
) -> None:
    await opt_in(auth_client, alice, session)
    resp = await ask(auth_client, alice, "what is a mutex")
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "AI_NOT_CONFIGURED"


async def test_needs_consent(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await make_user(session, alice)
    resp = await ask(auth_client, alice, "what is a mutex")
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "AI_CONSENT_REQUIRED"
    assert fake_ai.parse_calls == []


async def test_status_reports_consent_and_pending_notes(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    await note(auth_client, session, alice, "<p>A mutex protects shared state.</p>")
    body = (await auth_client.get(f"{AI}/status", headers=alice.h)).json()
    assert body["available"] and body["opted_in"]
    assert (body["indexed_notes"], body["pending_notes"]) == (0, 1)
    done = (await auth_client.post(f"{AI}/index", headers=alice.h)).json()
    assert done == {"indexed": 1, "pending": 0}


# --- Asking -------------------------------------------------------------------------------


async def test_answer_cites_the_users_note(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    video = await note(auth_client, session, alice, "<p>A mutex protects shared state.</p>")
    fake_ai.payload = {"answer": "It protects shared state.", "cited": [1]}
    body = (await ask(auth_client, alice, "What is a mutex?")).json()
    assert body["answer"] == "It protects shared state."
    assert [s["video_id"] for s in body["sources"]] == [str(video.id)]
    assert body["sources"][0]["title"] == video.title


async def test_other_users_notes_are_never_searched(
    auth_client: httpx.AsyncClient,
    session: AsyncSession,
    alice: Actor,
    bob: Actor,
    fake_ai: FakeAIProvider,
) -> None:
    await opt_in(auth_client, alice, session)
    await opt_in(auth_client, bob, session)
    await note(auth_client, session, bob, "<p>A mutex protects shared state.</p>")
    fake_ai.payload = {"answer": "leak", "cited": [1]}
    body = (await ask(auth_client, alice, "What is a mutex?")).json()
    assert body["sources"] == []
    assert fake_ai.parse_calls == []  # nothing to ground an answer on: the model is not called
    assert await chunk_count(session, alice) == 0


async def test_citations_the_model_invents_are_dropped(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    await note(auth_client, session, alice, "<p>A mutex protects shared state.</p>")
    fake_ai.payload = {"answer": "ok", "cited": [7, 0, -1]}
    assert (await ask(auth_client, alice, "What is a mutex?")).json()["sources"] == []


async def test_edited_notes_are_reindexed(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    video = await note(auth_client, session, alice, "<p>Quicksort picks a pivot.</p>")
    fake_ai.payload = {"answer": "a", "cited": [1]}
    assert (await ask(auth_client, alice, "quicksort pivot")).json()["sources"]
    assert (
        await put(auth_client, alice, video, "<p>Heaps use a binary tree.</p>")
    ).status_code == 200
    again = (await ask(auth_client, alice, "quicksort pivot")).json()
    assert again["sources"] == []
    assert (await ask(auth_client, alice, "heaps binary tree")).json()["sources"]


async def test_clearing_a_note_removes_its_chunks(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    video = await note(auth_client, session, alice, "<p>Quicksort picks a pivot.</p>")
    await auth_client.post(f"{AI}/index", headers=alice.h)
    assert await chunk_count(session, alice) == 1
    await put(auth_client, alice, video, "<p></p>")
    await auth_client.post(f"{AI}/index", headers=alice.h)
    assert await chunk_count(session, alice) == 0


async def test_opting_out_deletes_embeddings(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    await note(auth_client, session, alice, "<p>Quicksort picks a pivot.</p>")
    await auth_client.post(f"{AI}/index", headers=alice.h)
    assert await chunk_count(session, alice) == 1
    await auth_client.put(f"{AI}/consent", json={"opted_in": False}, headers=alice.h)
    assert await chunk_count(session, alice) == 0
    assert (await ask(auth_client, alice, "quicksort")).status_code == 403


async def test_provider_failure_is_a_clean_502(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    await note(auth_client, session, alice, "<p>Quicksort picks a pivot.</p>")
    fake_ai.fail = True
    resp = await ask(auth_client, alice, "quicksort pivot")
    assert resp.status_code == 502
    assert resp.json()["error"]["code"] == "AI_UNAVAILABLE"
    assert "quicksort" not in resp.text.lower()


async def test_daily_limit(
    auth_client: httpx.AsyncClient,
    session: AsyncSession,
    alice: Actor,
    fake_ai: FakeAIProvider,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "AI_DAILY_LIMIT", 2)
    await opt_in(auth_client, alice, session)
    codes = [(await ask(auth_client, alice, "anything at all")).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


# --- Quiz ---------------------------------------------------------------------------------

GOOD: dict[str, Any] = {
    "question": "What does a mutex protect?",
    "options": ["Shared state", "The network", "The disk", "The GPU"],
    "answer_index": 0,
    "explanation": "It serialises access to shared state.",
}


async def test_quiz_keeps_only_well_formed_questions(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    video = await note(auth_client, session, alice, "<p>A mutex protects shared state.</p>")
    bad_index = {**GOOD, "answer_index": 9}
    bad_options = {**GOOD, "options": ["a", "b"]}
    fake_ai.payload = {"questions": [bad_index, GOOD, bad_options]}
    resp = await auth_client.post(
        f"{AI}/quiz", json={"video_id": str(video.id), "count": 5}, headers=alice.h
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["questions"] == [GOOD]


async def test_quiz_needs_a_note(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    video = await note(auth_client, session, alice, "<p></p>")
    resp = await auth_client.post(f"{AI}/quiz", json={"video_id": str(video.id)}, headers=alice.h)
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "NOTE_EMPTY"


async def test_quiz_of_someone_elses_video_is_404(
    auth_client: httpx.AsyncClient,
    session: AsyncSession,
    alice: Actor,
    bob: Actor,
    fake_ai: FakeAIProvider,
) -> None:
    await opt_in(auth_client, alice, session)
    await opt_in(auth_client, bob, session)
    video = await note(auth_client, session, bob, "<p>A mutex protects shared state.</p>")
    resp = await auth_client.post(f"{AI}/quiz", json={"video_id": str(video.id)}, headers=alice.h)
    assert resp.status_code == 404
    assert uuid.UUID(str(video.id))
