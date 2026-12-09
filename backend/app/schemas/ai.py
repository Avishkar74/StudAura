import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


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


class ActionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    kind: str
    summary: str
    status: str
    result: str | None
    created_at: datetime
    resolved_at: datetime | None


class AgentResponse(BaseModel):
    reply: str
    proposals: list[ActionRead]


class MemoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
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
