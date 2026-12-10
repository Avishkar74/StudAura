"""The learning agent: streaming, saved chats, shared cap, memory relevance, weekly cache,
library-first search, spaced revision planning, revision quizzes, dashboard tool."""

import json
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.settings import settings
from app.integrations.ai.fake import FakeAIProvider
from app.models import AiMemory, AiUsage
from app.services.agent import MEMORY_LIMIT
from app.services.ai_learning import LADDER, next_interval
from tests.api.helpers import Actor, add_video, create, set_progress
from tests.api.test_ai import AI, note, opt_in
from tests.api.test_ai_agent import call, chat, say, tool_results

# --- Streaming and saved conversations ----------------------------------------------------------


def events(resp: httpx.Response) -> list[dict]:  # type: ignore[type-arg]
    return [json.loads(line[6:]) for line in resp.text.splitlines() if line.startswith("data: ")]


async def test_streaming_sends_progress_then_the_same_body_as_json(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    fake_ai.script = [call("get_dashboard"), say("You have no paths yet.")]
    resp = await auth_client.post(f"{AI}/agent/stream", json={"message": "hi"}, headers=alice.h)
    assert resp.headers["content-type"].startswith("text/event-stream")
    got = events(resp)
    assert got[0]["type"] == "conversation"
    assert {"type": "tool", "name": "get_dashboard"} in got
    assert "".join(e["text"] for e in got if e["type"] == "delta").strip() == (
        "You have no paths yet."
    )
    assert got[-1]["type"] == "done" and got[-1]["reply"] == "You have no paths yet."
    assert got[-1]["conversation_id"] == got[0]["id"]


async def test_streaming_reports_provider_failure_as_an_event(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    fake_ai.script = []
    resp = await auth_client.post(f"{AI}/agent/stream", json={"message": "hi"}, headers=alice.h)
    assert events(resp)[-1]["code"] == "AI_UNAVAILABLE"


async def test_conversations_are_saved_continued_from_the_server_and_private(
    auth_client: httpx.AsyncClient,
    session: AsyncSession,
    alice: Actor,
    bob: Actor,
    fake_ai: FakeAIProvider,
) -> None:
    await opt_in(auth_client, alice, session)
    await opt_in(auth_client, bob, session)
    fake_ai.script = [say("First answer."), say("Second answer.")]
    first = (await chat(auth_client, alice, "first question")).json()
    cid = first["conversation_id"]
    await chat(auth_client, alice, "follow up", conversation_id=cid)
    sent = fake_ai.tool_requests[-1]
    assert [m["content"] for m in sent[1:]] == ["first question", "First answer.", "follow up"]

    [listed] = (await auth_client.get(f"{AI}/conversations", headers=alice.h)).json()
    assert (listed["id"], listed["title"]) == (cid, "first question")
    messages = (await auth_client.get(f"{AI}/conversations/{cid}", headers=alice.h)).json()
    assert [m["role"] for m in messages] == ["user", "assistant", "user", "assistant"]

    assert (await auth_client.get(f"{AI}/conversations/{cid}", headers=bob.h)).status_code == 404
    assert (await chat(auth_client, bob, "x", conversation_id=cid)).status_code == 404
    assert (await auth_client.delete(f"{AI}/conversations/{cid}", headers=bob.h)).status_code == 404
    assert (
        await auth_client.delete(f"{AI}/conversations/{cid}", headers=alice.h)
    ).status_code == 204
    assert (await auth_client.get(f"{AI}/conversations", headers=alice.h)).json() == []


# --- Shared daily cap ---------------------------------------------------------------------------


async def test_the_daily_cap_is_counted_in_the_database(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    settings.AI_DAILY_LIMIT = 2
    await opt_in(auth_client, alice, session)
    fake_ai.script = [say("a"), say("b"), say("c")]
    assert (await chat(auth_client, alice)).status_code == 200
    assert (await chat(auth_client, alice)).status_code == 200
    assert (await chat(auth_client, alice)).status_code == 429
    usage = (
        await session.execute(select(AiUsage.count).where(AiUsage.user_id == alice.id))
    ).scalar_one()
    assert usage == 3  # the refused call is counted too


# --- Memory: relevant ones only, goals and pace always ------------------------------------------


async def test_only_relevant_memories_reach_the_prompt(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    for i in range(MEMORY_LIMIT + 4):
        session.add(AiMemory(user_id=alice.id, text=f"enjoys gardening tomatoes {i}"))
    session.add(AiMemory(user_id=alice.id, kind="weak_topic", text="graph traversal bfs"))
    session.add(AiMemory(user_id=alice.id, kind="goal", text="Goal: pass the exam"))
    await session.flush()
    fake_ai.script = [say("ok")]
    await chat(auth_client, alice, "help me with graph traversal bfs")
    system = fake_ai.tool_requests[-1][0]["content"]
    assert "[weak_topic] graph traversal bfs" in system
    assert "[goal] Goal: pass the exam" in system
    assert system.count("gardening") <= MEMORY_LIMIT - 1


# --- Weekly review: once a week -----------------------------------------------------------------

REVIEW = {"summary": "Good week.", "wins": ["Wrote notes"], "gaps": [], "next_steps": ["Revise"]}


async def test_weekly_review_is_made_once_a_week_and_reused(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    await note(auth_client, session, alice, "<p>Quicksort picks a pivot.</p>")
    fake_ai.payload = REVIEW
    first = (await auth_client.get(f"{AI}/weekly-review", headers=alice.h)).json()
    second = (await auth_client.get(f"{AI}/weekly-review", headers=alice.h)).json()
    assert first == second and first["summary"] == "Good week."
    assert len(fake_ai.parse_calls) == 1

    fake_ai.payload = {**REVIEW, "summary": "Rewritten."}
    redo = (await auth_client.post(f"{AI}/weekly-review", headers=alice.h)).json()
    assert redo["summary"] == "Rewritten."
    cached = (await auth_client.get(f"{AI}/weekly-review", headers=alice.h)).json()
    assert cached["summary"] == "Rewritten."


# --- find_videos: library first -----------------------------------------------------------------


async def test_find_videos_prefers_the_students_own_library_with_a_reason(
    auth_client: httpx.AsyncClient,
    session: AsyncSession,
    alice: Actor,
    bob: Actor,
    fake_ai: FakeAIProvider,
) -> None:
    await opt_in(auth_client, alice, session)
    await opt_in(auth_client, bob, session)
    path = await create(auth_client, alice, "Concurrency")
    mine = await add_video(session, path["id"], 1, title="Mutex and locks explained")
    other = await create(auth_client, bob, "Bob")
    await add_video(session, other["id"], 1, title="Mutex deep dive by Bob")
    fake_ai.script = [call("find_videos", topic="mutex locks"), say("ok")]
    await chat(auth_client, alice)
    picks = json.loads(tool_results(fake_ai)[0])
    assert [p["video_id"] for p in picks] == [str(mine.id)]  # never Bob's library
    assert picks[0]["source"] == "library" and "library" in picks[0]["why"]


# --- plan_revision: spaced repetition -----------------------------------------------------------


def test_the_interval_ladder() -> None:
    assert [next_interval(n, None) for n in range(5)] == [1, 3, 7, 21, 21]
    assert next_interval(3, 0.4) == LADDER[0]  # a weak quiz restarts the ladder
    assert next_interval(1, 0.9) == LADDER[2]  # a strong one skips ahead
    assert next_interval(1, 0.7) == LADDER[1]


async def test_plan_revision_queues_what_is_due_and_explains_why(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    path = await create(auth_client, alice, "Algorithms")
    due = await add_video(session, path["id"], 1, title="Heaps")
    fresh = await add_video(session, path["id"], 2, title="Tries")
    now = datetime.now(UTC)
    await set_progress(
        session,
        alice,
        due,
        learning_status="COMPLETED",
        ever_completed_at=now - timedelta(days=3),
        last_watched_at=now - timedelta(days=3),
    )
    await set_progress(
        session,
        alice,
        fresh,
        learning_status="COMPLETED",
        ever_completed_at=now,
        last_watched_at=now,
    )
    fake_ai.script = [call("plan_revision"), say("Planned.")]
    [action] = (await chat(auth_client, alice, "plan my revision")).json()["proposals"]
    assert action["kind"] == "plan_revision" and action["status"] == "applied"
    assert "Heaps" in action["summary"] and "Tries" not in action["summary"]
    assert action["reason"].startswith("Spaced repetition")
    queue = (await auth_client.get("/api/v1/revisions", headers=alice.h)).json()
    assert [i["video_id"] for i in queue["items"]] == [str(due.id)]

    fake_ai.script = [call("plan_revision"), say("Nothing.")]
    await chat(auth_client, alice)
    assert tool_results(fake_ai)[0].startswith("Nothing needs revising")
    sessions = [
        m
        for m in (await auth_client.get(f"{AI}/memories", headers=alice.h)).json()
        if m["kind"] == "session"
    ]
    assert len(sessions) == 1 and "Heaps" in sessions[0]["text"]


# --- take_revision: cited quiz, scored on the server --------------------------------------------

QUIZ = {
    "questions": [
        {
            "question": "What does a mutex protect?",
            "options": ["Shared state", "The network", "The disk", "The GPU"],
            "answer_index": 0,
            "explanation": "It serialises access.",
            "source": 1,
        },
        {
            "question": "Who holds a mutex?",
            "options": ["One thread", "All threads", "The kernel", "Nobody"],
            "answer_index": 0,
            "explanation": "One holder at a time.",
            "source": 1,
        },
        {  # cites an excerpt that was never supplied: dropped
            "question": "Invented?",
            "options": ["a", "b", "c", "d"],
            "answer_index": 0,
            "explanation": "",
            "source": 9,
        },
    ]
}


async def test_a_revision_quiz_hides_answers_scores_on_the_server_and_records_weak_spots(
    auth_client: httpx.AsyncClient,
    session: AsyncSession,
    alice: Actor,
    bob: Actor,
    fake_ai: FakeAIProvider,
) -> None:
    await opt_in(auth_client, alice, session)
    await opt_in(auth_client, bob, session)
    video = await note(auth_client, session, alice, "<p>A mutex protects shared state.</p>")
    fake_ai.payload = QUIZ
    fake_ai.script = [call("take_revision", topic="mutex shared state"), say("Here you go.")]
    body = (await chat(auth_client, alice, "quiz me on mutexes")).json()
    quiz = body["quiz"]
    assert len(quiz["questions"]) == 2
    assert "answer_index" not in json.dumps(quiz)
    assert quiz["sources"][0]["video_id"] == str(video.id)

    url = f"{AI}/quizzes/{quiz['id']}/answers"
    assert (await auth_client.post(url, json={"answers": [0, 1]}, headers=bob.h)).status_code == 404
    assert (await auth_client.post(url, json={"answers": [0]}, headers=alice.h)).status_code == 422
    result = (await auth_client.post(url, json={"answers": [0, 1]}, headers=alice.h)).json()
    assert (result["score"], result["total"]) == (1, 2)
    assert [r["correct"] for r in result["results"]] == [True, False]
    assert (
        await auth_client.post(url, json={"answers": [0, 0]}, headers=alice.h)
    ).status_code == 409

    kinds = {m["kind"] for m in (await auth_client.get(f"{AI}/memories", headers=alice.h)).json()}
    assert {"weak_topic", "session"} <= kinds
    feed = (await auth_client.get(f"{AI}/actions", headers=alice.h)).json()
    quiz_action = next(a for a in feed if a["kind"] == "quiz")
    assert quiz_action["summary"].endswith("1/2") and quiz_action["undoable"] is False
    refused = await auth_client.post(f"{AI}/actions/{quiz_action['id']}/undo", headers=alice.h)
    assert refused.status_code == 409


async def test_no_notes_on_the_topic_means_no_quiz(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    fake_ai.script = [call("take_revision", topic="quantum chromodynamics"), say("None.")]
    body = (await chat(auth_client, alice)).json()
    assert body["quiz"] is None and "nothing on that topic" in tool_results(fake_ai)[0]


# --- Dashboard tool -----------------------------------------------------------------------------


async def test_the_dashboard_tool_reads_paths_goal_and_queue(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    path = await create(auth_client, alice, "Algorithms")
    fake_ai.script = [call("get_dashboard"), say("ok")]
    await chat(auth_client, alice)
    board = json.loads(tool_results(fake_ai)[0])
    assert [p["path_id"] for p in board["learning_paths"]] == [path["id"]]
    assert board["revision_queue"] == {"total": 0, "due_today_or_overdue": 0}
