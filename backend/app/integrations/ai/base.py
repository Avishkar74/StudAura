"""Provider-neutral AI interfaces. Routers and services depend on these, never on an SDK."""

from typing import Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

Message = dict[str, str]  # {"role": "system" | "user" | "assistant", "content": "..."}

# The size of note_chunks.embedding (changing it needs a migration and a re-embed).
EMBED_DIM = 768


class AIError(Exception):
    """The provider failed or returned something unusable. The message never holds user text."""


class LLMClient(Protocol):
    async def parse(self, messages: list[Message], schema: type[T]) -> T:
        """Chat completion constrained to `schema` (structured output), validated."""
        ...


class Embedder(Protocol):
    model: str

    async def embed(self, texts: list[str]) -> list[list[float]]:
        """One unit-length vector of `EMBED_DIM` floats per text, in order."""
        ...


class AIProvider(LLMClient, Embedder, Protocol):
    """What the routers get: one object that can both chat and embed."""
