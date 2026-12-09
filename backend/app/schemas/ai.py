import uuid

from pydantic import BaseModel, Field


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
