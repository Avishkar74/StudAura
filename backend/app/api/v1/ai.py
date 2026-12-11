from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from app.api.deps import AI, AiUser, CurrentUser, DbSession
from app.core.errors import ApiError
from app.core.metrics import ai_requests_total
from app.core.settings import settings
from app.integrations.ai.base import AIError
from app.repositories import ai as ai_repo
from app.repositories import notes as notes_repo
from app.repositories import progress as progress_repo
from app.schemas.ai import (
    AiConsent,
    AiStatus,
    AskRequest,
    AskResponse,
    IndexResult,
    QuizRequest,
    QuizResponse,
)
from app.services import ai as ai_service
from app.services.notes import plain_text_lines

router = APIRouter(prefix="/api/v1/ai", tags=["ai"])


def _unavailable(operation: str) -> ApiError:
    ai_requests_total.labels(operation=operation, outcome="provider_error").inc()
    return ApiError(502, "AI_UNAVAILABLE", "The AI service didn't respond. Try again.")


@router.get("/status", response_model=AiStatus)
async def status(user: CurrentUser, db: DbSession, provider: AI) -> AiStatus:
    return AiStatus(
        available=settings.AI_ENABLED,
        opted_in=await ai_repo.get_opt_in(db, user.id),
        indexed_notes=await ai_repo.indexed_note_count(db, user.id, provider.model),
        pending_notes=await ai_repo.count_stale(db, user.id, provider.model),
        chat_model=settings.AI_CHAT_MODEL,
        embed_model=provider.model,
    )


@router.put("/consent", response_model=AiConsent)
async def set_consent(body: AiConsent, user: CurrentUser, db: DbSession) -> AiConsent:
    """Opt in or out. Opting out also deletes the user's embeddings."""
    await ai_repo.set_opt_in(db, user.id, body.opted_in)
    await db.commit()
    return body


@router.post("/index", response_model=IndexResult)
async def index(user: AiUser, db: DbSession, provider: AI) -> IndexResult:
    """Embed the notes that are new or changed (asking does this on demand too)."""
    try:
        done = await ai_service.index_pending(db, provider, user.id, limit=100)
    except AIError:
        raise _unavailable("index") from None
    ai_requests_total.labels(operation="index", outcome="ok").inc()
    return IndexResult(indexed=done, pending=await ai_repo.count_stale(db, user.id, provider.model))


@router.post("/ask", response_model=AskResponse)
async def ask(body: AskRequest, user: AiUser, db: DbSession, provider: AI) -> AskResponse:
    """Answer from the caller's own notes, citing the videos the answer came from."""
    try:
        result = await ai_service.ask(db, provider, user.id, body.question.strip())
    except AIError:
        raise _unavailable("ask") from None
    ai_requests_total.labels(
        operation="ask", outcome="ok" if result.sources else "no_sources"
    ).inc()
    return result


@router.post("/quiz", response_model=QuizResponse)
async def quiz(body: QuizRequest, user: AiUser, db: DbSession, provider: AI) -> QuizResponse:
    """Multiple-choice questions from the caller's note on one video."""
    if await progress_repo.get_accessible_video(db, user.id, body.video_id) is None:
        raise HTTPException(status_code=404, detail="Video not found")
    note = await notes_repo.get_note(db, user.id, body.video_id)
    if note is None or not plain_text_lines(note.body):
        raise ApiError(422, "NOTE_EMPTY", "Write a note on this video first, then take the quiz.")
    try:
        questions = await ai_service.quiz(provider, note.body, body.count)
    except AIError:
        raise _unavailable("quiz") from None
    if not questions:
        raise _unavailable("quiz")
    ai_requests_total.labels(operation="quiz", outcome="ok").inc()
    return QuizResponse(questions=questions)


SCAN_TYPES = {"image/jpeg", "image/png", "image/webp"}
SCAN_MAX_BYTES = 8 * 1024 * 1024
# Kept short on purpose: small local vision models skip lines when given long instructions.
SCAN_PROMPT = (
    "Transcribe all the text in this image, line by line. Output only the text. "
    "If there is no readable text, reply with exactly NO_TEXT."
)


class ScanResult(BaseModel):
    text: str


@router.post("/scan-notes", response_model=ScanResult)
async def scan_notes(request: Request, user: AiUser, provider: AI) -> ScanResult:
    """Read a photo of notes into text. The image is sent to the AI provider and never stored.

    The body is the raw image (Content-Type image/jpeg, png or webp). Nothing is saved here: the
    student reviews the text and adds it to a note, which the normal autosave stores.
    """
    mime = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if mime not in SCAN_TYPES:
        raise ApiError(415, "UNSUPPORTED_IMAGE", "Use a JPEG, PNG or WebP photo.")
    if int(request.headers.get("content-length") or 0) > SCAN_MAX_BYTES:
        raise ApiError(413, "IMAGE_TOO_LARGE", "That photo is over 8 MB. Try a smaller one.")
    image = await request.body()
    if len(image) > SCAN_MAX_BYTES:
        raise ApiError(413, "IMAGE_TOO_LARGE", "That photo is over 8 MB. Try a smaller one.")
    if not image:
        raise ApiError(422, "EMPTY_IMAGE", "The photo was empty. Try again.")
    try:
        text = (await provider.read_image(image, mime, SCAN_PROMPT)).strip()
    except AIError:
        raise _unavailable("scan") from None
    if not text or text == "NO_TEXT":
        raise ApiError(422, "NO_TEXT_FOUND", "We couldn't find readable notes in that photo.")
    ai_requests_total.labels(operation="scan", outcome="ok").inc()
    return ScanResult(text=text[:20_000])
