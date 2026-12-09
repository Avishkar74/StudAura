"""The study assistant: chat, confirm-before-write actions, memories, weekly review, coach."""

import uuid

from fastapi import APIRouter, Response

from app.api.deps import AI, AiConsentUser, AiUser, DbSession, YouTube
from app.core.errors import ApiError
from app.core.metrics import ai_actions_total, ai_requests_total
from app.integrations.ai.base import AIError
from app.repositories import ai as ai_repo
from app.schemas.ai import (
    ActionRead,
    AgentRequest,
    AgentResponse,
    CoachResponse,
    MemoryRead,
    WeeklyReviewRead,
)
from app.services import agent as agent_service
from app.services import ai_actions, ai_workflows

router = APIRouter(prefix="/api/v1/ai", tags=["ai"])


def _unavailable(operation: str) -> ApiError:
    ai_requests_total.labels(operation=operation, outcome="provider_error").inc()
    return ApiError(502, "AI_UNAVAILABLE", "The AI service didn't respond. Try again.")


@router.post("/agent", response_model=AgentResponse)
async def chat(
    body: AgentRequest, user: AiUser, db: DbSession, provider: AI, youtube: YouTube
) -> AgentResponse:
    """One assistant turn. Anything it wants to change comes back as a pending proposal."""
    ctx = agent_service.Context(
        db=db, provider=provider, youtube=youtube, user_id=user.id, timezone=body.timezone
    )
    try:
        result = await agent_service.run_agent(
            ctx, body.message.strip(), [m.model_dump() for m in body.history]
        )
    except AIError:
        await db.rollback()
        raise _unavailable("agent") from None
    await db.commit()
    ai_requests_total.labels(operation="agent", outcome="ok").inc()
    return AgentResponse(
        reply=result.reply, proposals=[ActionRead.model_validate(a) for a in result.proposals]
    )


@router.get("/actions", response_model=list[ActionRead])
async def activity(user: AiConsentUser, db: DbSession) -> list[ActionRead]:
    """The student's recent assistant suggestions and what became of each."""
    return [ActionRead.model_validate(a) for a in await ai_repo.list_actions(db, user.id)]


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
        if await ai_repo.get_action(db, uid, action_id) is None:
            raise ApiError(404, "NOT_FOUND", "That suggestion doesn't exist.")
        raise ApiError(409, "ACTION_ALREADY_HANDLED", "That suggestion was already handled.")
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
        if await ai_repo.get_action(db, user.id, action_id) is None:
            raise ApiError(404, "NOT_FOUND", "That suggestion doesn't exist.")
        raise ApiError(409, "ACTION_ALREADY_HANDLED", "That suggestion was already handled.")
    await db.commit()
    ai_actions_total.labels(kind=action.kind, outcome="rejected").inc()
    return ActionRead.model_validate(action)


@router.get("/memories", response_model=list[MemoryRead])
async def memories(user: AiConsentUser, db: DbSession) -> list[MemoryRead]:
    return [MemoryRead.model_validate(m) for m in await ai_repo.list_memories(db, user.id)]


@router.delete("/memories/{memory_id}", status_code=204)
async def forget(memory_id: uuid.UUID, user: AiConsentUser, db: DbSession) -> Response:
    if not await ai_repo.delete_memory(db, user.id, memory_id):
        raise ApiError(404, "NOT_FOUND", "That memory doesn't exist.")
    await db.commit()
    return Response(status_code=204)


@router.post("/weekly-review", response_model=WeeklyReviewRead)
async def weekly_review(
    user: AiUser, db: DbSession, provider: AI, timezone: str = "UTC"
) -> WeeklyReviewRead:
    """A short review of the student's last seven days, from their own stats and notes."""
    try:
        review = await ai_workflows.weekly_review(db, provider, user.id, timezone[:64])
    except AIError:
        raise _unavailable("weekly_review") from None
    ai_requests_total.labels(operation="weekly_review", outcome="ok").inc()
    return review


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
