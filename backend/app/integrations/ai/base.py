"""Provider-neutral AI interfaces. Routers and services depend on these, never on an SDK."""

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

# An OpenAI-style chat message: {"role": ..., "content": ...}, plus tool_calls / tool_call_id.
Message = dict[str, Any]

# The size of note_chunks.embedding (changing it needs a migration and a re-embed).
EMBED_DIM = 768


class AIError(Exception):
    """The provider failed or returned something unusable. The message never holds user text."""


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: str  # the model's raw JSON text; callers validate it


@dataclass(frozen=True)
class AssistantTurn:
    content: str | None
    tool_calls: list[ToolCall] = field(default_factory=list)


class LLMClient(Protocol):
    async def chat_tools(
        self, messages: list[Message], tools: list[dict[str, Any]]
    ) -> AssistantTurn:
        """One model turn that may ask to call tools (OpenAI function-calling format)."""
        ...

    def stream_tools(
        self, messages: list[Message], tools: list[dict[str, Any]]
    ) -> AsyncIterator["str | AssistantTurn"]:
        """Like `chat_tools`, streamed: text deltas as they arrive, then the whole turn last."""
        ...

    async def parse(self, messages: list[Message], schema: type[T]) -> T:
        """Chat completion constrained to `schema` (structured output), validated."""
        ...

    async def read_image(self, image: bytes, mime: str, instruction: str) -> str:
        """Ask a vision model about one image; returns its text answer."""
        ...


class Embedder(Protocol):
    model: str

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """One unit-length vector of `EMBED_DIM` floats per text, in order."""
        ...


class AIProvider(LLMClient, Embedder, Protocol):
    """What the routers get: one object that can both chat and embed."""
