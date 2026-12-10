import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field

UNDOABLE_KINDS = frozenset({"remember", "plan_revision"})


class AiStatus(BaseModel):
    available: bool  # the server has AI switched on
    opted_in: bool
    indexed_notes: int
    pending_notes: int
    chat_model: str
    embed_model: str


class AiConsent(BaseModel):
    opted_in: bool


class IndexResult(BaseModel):
    indexed: int
    pending: int


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class Source(BaseModel):
    video_id: uuid.UUID
    title: str
    snippet: str
    score: float


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]


class QuizRequest(BaseModel):
    video_id: uuid.UUID
    count: int = Field(default=5, ge=1, le=10)


class QuizQuestion(BaseModel):
    question: str
    options: list[str]
    answer_index: int
    explanation: str


class QuizResponse(BaseModel):
    questions: list[QuizQuestion]


class AgentMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=2000)


class AgentRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    history: list[AgentMessage] = Field(default_factory=list, max_length=10)
    # The browser's timezone, used when the student has no goal yet.
    timezone: str = Field(default="UTC", max_length=64)
    # Continue a saved conversation (its history is read from the server); omit to start one.
    conversation_id: uuid.UUID | None = None


class ActionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    summary: str
    status: str
    result: str | None
    reason: str | None = None
    created_at: datetime
    resolved_at: datetime | None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def undoable(self) -> bool:
        return self.status == "applied" and self.kind in UNDOABLE_KINDS


class QuizPublicQuestion(BaseModel):
    question: str
    options: list[str]
    source: int


class QuizSource(BaseModel):
    n: int
    video_id: uuid.UUID
    title: str
    snippet: str


class QuizPublic(BaseModel):
    """A revision quiz as the browser sees it before answering: no correct answers."""

    id: uuid.UUID
    topic: str
    questions: list[QuizPublicQuestion]
    sources: list[QuizSource]
    answered: bool = False


class QuizAnswers(BaseModel):
    answers: list[int] = Field(min_length=1, max_length=10)


class QuizQuestionResult(BaseModel):
    correct: bool
    chosen: int
    answer_index: int
    explanation: str
    source: int


class QuizResult(BaseModel):
    id: uuid.UUID
    score: int
    total: int
    results: list[QuizQuestionResult]
    weak_points: list[str]
    sources: list[QuizSource]


class AgentSource(BaseModel):
    video_id: uuid.UUID
    title: str
    snippet: str
    score: float | None = None


class AgentResponse(BaseModel):
    reply: str
    # Every change this turn: pending suggestions and changes already applied.
    proposals: list[ActionRead]
    conversation_id: uuid.UUID | None = None
    # Notes the answer drew on (citations).
    sources: list[AgentSource] = Field(default_factory=list)
    quiz: QuizPublic | None = None


class ConversationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    role: str
    content: str
    extra: dict[str, Any] | None
    created_at: datetime


class MemoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    text: str
    created_at: datetime


class WeeklyReviewRead(BaseModel):
    summary: str
    wins: list[str]
    gaps: list[str]
    next_steps: list[str]
    had_activity: bool


class CoachResponse(BaseModel):
    video_id: uuid.UUID
    title: str
    questions: list[QuizQuestion]
