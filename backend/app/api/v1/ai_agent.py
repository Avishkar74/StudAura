"""The learning agent: chat (JSON or streamed), saved conversations, actions (confirm, reject,
undo), memories, weekly review, revision quizzes."""

import json
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    AI,
    DAILY_LIMIT_ERROR,
    AiConsentUser,
    AiUser,
    DbSession,
    YouTube,
)
from app.core.errors import ApiError
from app.core.metrics import ai_actions_total, ai_requests_total
from app.integrations.ai.base import AIError
from app.repositories import ai as ai_repo
from app.repositories import goals as goals_repo
from app.schemas.ai import (
    ActionRead,
    AgentRequest,
    AgentResponse,
    AgentSource,
    CoachResponse,
    ConversationRead,
    MemoryRead,
    MessageRead,
    QuizAnswers,
    QuizPublic,
    QuizResult,
    WeeklyReviewRead,
)
from app.services import agent as agent_service
from app.services import ai as ai_service
from app.services import ai_actions, ai_learning, ai_workflows
from app.services import goals as goal_rules

router = APIRouter(prefix="/api/v1/ai", tags=["ai"])


def _unavailable(operation: str) -> ApiError:
    ai_requests_total.labels(operation=operation, outcome="provider_error").inc()
    return ApiError(502, "AI_UNAVAILABLE", "The AI service didn't respond. Try again.")


# --- Chat ---------------------------------------------------------------------------------------


async def _start_turn(
    db: AsyncSession, user_id: uuid.UUID, body: AgentRequest
) -> tuple[uuid.UUID, list[dict[str, str]]]:
    """Open or continue a conversation and save the student's message. Returns its history."""
    message = body.message.strip()
    if body.conversation_id is not None:
        conversation = await ai_repo.get_conversation(db, user_id, body.conversation_id)
        if conversation is None:
            raise ApiError(404, "NOT_FOUND", "That conversation doesn't exist.")
        saved = await ai_repo.list_messages(db, user_id, conversation.id)
        history = [{"role": m.role, "content": m.content} for m in saved]
    else:
        conversation = await ai_repo.create_conversation(db, user_id, message[:60])
        history = [m.model_dump() for m in body.history]
    await ai_repo.add_message(db, user_id, conversation.id, "user", message)
    return conversation.id, history


async def _finish_turn(
    db: AsyncSession,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    result: agent_service.AgentResult,
) -> AgentResponse:
    response = AgentResponse(
        reply=result.reply,
        proposals=[ActionRead.model_validate(a) for a in result.proposals],
        conversation_id=conversation_id,
        sources=[AgentSource(**s) for s in result.sources],
        quiz=QuizPublic(**ai_learning.public_quiz(result.quiz)) if result.quiz else None,
    )
    extra = response.model_dump(mode="json", include={"proposals", "sources", "quiz"})
    await ai_repo.add_message(db, user_id, conversation_id, "assistant", result.reply, extra)
    await db.commit()
    ai_requests_total.labels(operation="agent", outcome="ok").inc()
    return response


def _context(
    db: AsyncSession, provider: Any, youtube: Any, user_id: uuid.UUID, body: AgentRequest
) -> agent_service.Context:
    return agent_service.Context(
        db=db, provider=provider, youtube=youtube, user_id=user_id, timezone=body.timezone
    )


@router.post("/agent", response_model=AgentResponse)
async def chat(
    body: AgentRequest, user: AiUser, db: DbSession, provider: AI, youtube: YouTube
) -> AgentResponse:
    """One agent turn, answered in one piece."""
    uid = user.id
    conversation_id, history = await _start_turn(db, uid, body)
    try:
        result = await agent_service.run_agent(
            _context(db, provider, youtube, uid, body), body.message.strip(), history
        )
    except AIError:
        await db.rollback()
        raise _unavailable("agent") from None
    return await _finish_turn(db, uid, conversation_id, result)


def _sse(event: dict[str, Any]) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"


@router.post("/agent/stream")
async def chat_stream(
    body: AgentRequest, user: AiUser, db: DbSession, provider: AI, youtube: YouTube
) -> StreamingResponse:
    """One agent turn as server-sent events: `conversation`, `tool`, `delta`, then `done` (the
    same body as POST /agent) or `error`."""
    uid = user.id
    conversation_id, history = await _start_turn(db, uid, body)
    ctx = _context(db, provider, youtube, uid, body)

    async def events() -> AsyncIterator[str]:
        yield _sse({"type": "conversation", "id": str(conversation_id)})
        try:
            async for event in agent_service.agent_events(ctx, body.message.strip(), history):
                if event["type"] == "result":
                    done = await _finish_turn(db, uid, conversation_id, event["result"])
                    yield _sse({"type": "done", **done.model_dump(mode="json")})
                else:
                    yield _sse(event)
        except AIError:
            await db.rollback()
            ai_requests_total.labels(operation="agent", outcome="provider_error").inc()
            yield _sse(
                {
                    "type": "error",
                    "code": "AI_UNAVAILABLE",
                    "message": "The AI service didn't respond. Try again.",
                }
            )

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# --- Conversations ------------------------------------------------------------------------------


@router.get("/conversations", response_model=list[ConversationRead])
async def conversations(user: AiConsentUser, db: DbSession) -> list[ConversationRead]:
    return [
        ConversationRead.model_validate(c) for c in await ai_repo.list_conversations(db, user.id)
    ]


@router.get("/conversations/{conversation_id}", response_model=list[MessageRead])
async def conversation_messages(
    conversation_id: uuid.UUID, user: AiConsentUser, db: DbSession
) -> list[MessageRead]:
    if await ai_repo.get_conversation(db, user.id, conversation_id) is None:
        raise ApiError(404, "NOT_FOUND", "That conversation doesn't exist.")
    return [
        MessageRead.model_validate(m)
        for m in await ai_repo.list_messages(db, user.id, conversation_id)
    ]


@router.delete("/conversations/{conversation_id}", status_code=204)
async def delete_conversation(
    conversation_id: uuid.UUID, user: AiConsentUser, db: DbSession
) -> Response:
    if not await ai_repo.delete_conversation(db, user.id, conversation_id):
        raise ApiError(404, "NOT_FOUND", "That conversation doesn't exist.")
    await db.commit()
    return Response(status_code=204)


# --- Activity: confirm, reject, undo ------------------------------------------------------------


@router.get("/actions", response_model=list[ActionRead])
async def activity(user: AiConsentUser, db: DbSession, limit: int = 50) -> list[ActionRead]:
    """What the agent suggested or changed, why, and what became of each."""
    rows = await ai_repo.list_actions(db, user.id, max(1, min(limit, 100)))
    return [ActionRead.model_validate(a) for a in rows]


async def _missing_or_handled(db: AsyncSession, user_id: uuid.UUID, action_id: uuid.UUID) -> None:
    if await ai_repo.get_action(db, user_id, action_id) is None:
        raise ApiError(404, "NOT_FOUND", "That suggestion doesn't exist.")
    raise ApiError(409, "ACTION_ALREADY_HANDLED", "That suggestion was already handled.")


@router.post("/actions/{action_id}/confirm", response_model=ActionRead)
async def confirm(
    action_id: uuid.UUID, user: AiConsentUser, db: DbSession, youtube: YouTube
) -> ActionRead:
    """Carry out a pending proposal. Only the first confirmation wins."""
    uid = user.id
    action = None
    failure: str | None = None
    try:
        # A savepoint: if the action fails, its partial work and the claim are undone together.
        async with db.begin_nested():
            action = await ai_repo.claim_action(db, uid, action_id, "confirmed")
            if action is not None:
                kind = action.kind
                result = await ai_actions.execute(db, youtube, uid, action)
    except ai_actions.ExecutionError as exc:
        failure = str(exc)
    if action is None:
        await _missing_or_handled(db, uid, action_id)
    if failure is not None:
        await ai_repo.finish_action(db, uid, action_id, "failed", failure)
        ai_actions_total.labels(kind=kind, outcome="failed").inc()
    else:
        await ai_repo.finish_action(db, uid, action_id, "confirmed", result)
        ai_actions_total.labels(kind=kind, outcome="confirmed").inc()
    await db.commit()
    done = await ai_repo.get_action(db, uid, action_id)
    assert done is not None
    return ActionRead.model_validate(done)


@router.post("/actions/{action_id}/reject", response_model=ActionRead)
async def reject(action_id: uuid.UUID, user: AiConsentUser, db: DbSession) -> ActionRead:
    action = await ai_repo.claim_action(db, user.id, action_id, "rejected")
    if action is None:
        await _missing_or_handled(db, user.id, action_id)
    assert action is not None
    await db.commit()
    ai_actions_total.labels(kind=action.kind, outcome="rejected").inc()
    return ActionRead.model_validate(action)


@router.post("/actions/{action_id}/undo", response_model=ActionRead)
async def undo(action_id: uuid.UUID, user: AiConsentUser, db: DbSession) -> ActionRead:
    """Reverse a change the agent applied directly (revision plan, memory). Only once."""
    uid = user.id
    existing = await ai_repo.get_action(db, uid, action_id)
    if existing is None:
        raise ApiError(404, "NOT_FOUND", "That change doesn't exist.")
    if existing.kind not in ai_actions.UNDOABLE:
        raise ApiError(409, "NOT_UNDOABLE", "That change can't be undone.")
    async with db.begin_nested():
        action = await ai_repo.claim_applied(db, uid, action_id)
        if action is None:
            raise ApiError(409, "ACTION_ALREADY_HANDLED", "That change was already undone.")
        kind = action.kind
        result = await ai_actions.undo(db, uid, action)
    await ai_repo.finish_action(db, uid, action_id, "undone", result)
    await db.commit()
    ai_actions_total.labels(kind=kind, outcome="undone").inc()
    done = await ai_repo.get_action(db, uid, action_id)
    assert done is not None
    return ActionRead.model_validate(done)


# --- Memories -----------------------------------------------------------------------------------


@router.get("/memories", response_model=list[MemoryRead])
async def memories(user: AiConsentUser, db: DbSession) -> list[MemoryRead]:
    return [MemoryRead.model_validate(m) for m in await ai_repo.list_memories(db, user.id)]


@router.delete("/memories/{memory_id}", status_code=204)
async def forget(memory_id: uuid.UUID, user: AiConsentUser, db: DbSession) -> Response:
    if not await ai_repo.delete_memory(db, user.id, memory_id):
        raise ApiError(404, "NOT_FOUND", "That memory doesn't exist.")
    await db.commit()
    return Response(status_code=204)


# --- Weekly review: generated once per week, then reused ----------------------------------------


async def _week_start(db: AsyncSession, user_id: uuid.UUID, timezone: str) -> Any:
    goal = await goals_repo.get_goal(db, user_id)
    zone = goal_rules.load_timezone(goal.timezone if goal else timezone[:64]) or ZoneInfo("UTC")
    today = goal_rules.today_in(zone, datetime.now(UTC))
    return today - timedelta(days=today.weekday())


async def _generate_review(
    db: AsyncSession, provider: Any, user_id: uuid.UUID, timezone: str
) -> WeeklyReviewRead:
    week = await _week_start(db, user_id, timezone)
    try:
        review = await ai_workflows.weekly_review(db, provider, user_id, timezone[:64])
    except AIError:
        raise _unavailable("weekly_review") from None
    if review.had_activity:  # an empty week is recomputed (cheaply) until there is activity
        await ai_repo.save_weekly_review(db, user_id, week, review.model_dump())
        await db.commit()
    ai_requests_total.labels(operation="weekly_review", outcome="ok").inc()
    return review


@router.get("/weekly-review", response_model=WeeklyReviewRead)
async def weekly_review_cached(
    user: AiConsentUser, db: DbSession, provider: AI, timezone: str = "UTC"
) -> WeeklyReviewRead:
    """This week's review: made the first time it is asked for in a week, then reused."""
    cached = await ai_repo.get_weekly_review(db, user.id, await _week_start(db, user.id, timezone))
    if cached is not None:
        return WeeklyReviewRead(**cached)
    if await ai_service.over_daily_limit(db, user.id):
        raise ApiError(429, *DAILY_LIMIT_ERROR)
    return await _generate_review(db, provider, user.id, timezone)


@router.post("/weekly-review", response_model=WeeklyReviewRead)
async def weekly_review(
    user: AiUser, db: DbSession, provider: AI, timezone: str = "UTC"
) -> WeeklyReviewRead:
    """Write this week's review again, replacing the saved one."""
    return await _generate_review(db, provider, user.id, timezone)


# --- Revision quizzes ---------------------------------------------------------------------------


@router.post("/revision-coach", response_model=CoachResponse)
async def revision_coach(user: AiUser, db: DbSession, provider: AI) -> CoachResponse:
    """A quiz on the most urgent queued video that has a note."""
    try:
        coach = await ai_workflows.revision_coach(db, provider, user.id)
    except AIError:
        raise _unavailable("revision_coach") from None
    if coach is None or not coach.questions:
        raise ApiError(
            404, "NOTHING_TO_REVISE", "Nothing in your revision queue has a note to quiz you on."
        )
    ai_requests_total.labels(operation="revision_coach", outcome="ok").inc()
    return coach


@router.get("/quizzes/{quiz_id}", response_model=QuizPublic)
async def get_quiz(quiz_id: uuid.UUID, user: AiConsentUser, db: DbSession) -> QuizPublic:
    quiz = await ai_repo.get_quiz(db, user.id, quiz_id)
    if quiz is None:
        raise ApiError(404, "NOT_FOUND", "That quiz doesn't exist.")
    return QuizPublic(**ai_learning.public_quiz(quiz))


@router.post("/quizzes/{quiz_id}/answers", response_model=QuizResult)
async def answer_quiz(
    quiz_id: uuid.UUID, body: QuizAnswers, user: AiConsentUser, db: DbSession
) -> QuizResult:
    """Score the student's answers on the server and record weak spots."""
    uid = user.id
    quiz = await ai_repo.get_quiz(db, uid, quiz_id)
    if quiz is None:
        raise ApiError(404, "NOT_FOUND", "That quiz doesn't exist.")
    if quiz.answered_at is not None:
        raise ApiError(409, "QUIZ_ALREADY_ANSWERED", "You've already answered this quiz.")
    if len(body.answers) != quiz.total:
        raise ApiError(422, "WRONG_ANSWER_COUNT", f"Answer all {quiz.total} questions.")
    graded = await ai_learning.grade_quiz(db, uid, quiz, body.answers)
    await db.commit()
    return QuizResult(**graded)
