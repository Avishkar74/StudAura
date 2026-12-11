"""Deterministic offline provider for tests and CI (CLAUDE.md rule 10). Never touches the network.

Embeddings hash words into buckets, so texts that share words are close; that is enough to test
retrieval end to end. `parse` returns whatever payload the test sets, validated against the schema.
"""

import hashlib
import math
import re
from collections.abc import AsyncIterator
from typing import Any

from app.integrations.ai.base import EMBED_DIM, AIError, AssistantTurn, Message, T

_WORD = re.compile(r"[a-z0-9]+")


def fake_embedding(text: str, dim: int = EMBED_DIM) -> list[float]:
    vector = [0.0] * dim
    for word in _WORD.findall(text.lower()):
        vector[int.from_bytes(hashlib.sha256(word.encode()).digest()[:4], "big") % dim] += 1.0
    norm = math.sqrt(sum(x * x for x in vector))
    return [x / norm for x in vector] if norm else vector


class FakeAIProvider:
    model = "fake-embed"

    def __init__(self) -> None:
        self.payload: dict[str, Any] | None = None
        self.fail = False
        self.parse_calls: list[list[Message]] = []
        # Scripted tool-calling turns, returned in order; every request is recorded.
        self.script: list[AssistantTurn] = []
        self.tool_requests: list[list[Message]] = []
        # What read_image returns, and the images it was shown (mime, size).
        self.image_text = "Fake text read from the photo."
        self.images: list[tuple[str, int]] = []

    async def parse(self, messages: list[Message], schema: type[T]) -> T:
        self.parse_calls.append(messages)
        if self.fail or self.payload is None:
            raise AIError("fake provider failure")
        return schema.model_validate(self.payload)

    async def read_image(self, image: bytes, mime: str, instruction: str) -> str:
        self.images.append((mime, len(image)))
        if self.fail:
            raise AIError("fake provider failure")
        return self.image_text

    async def chat_tools(
        self, messages: list[Message], tools: list[dict[str, Any]]
    ) -> AssistantTurn:
        self.tool_requests.append([dict(m) for m in messages])
        if self.fail or not self.script:
            raise AIError("fake provider failure")
        return self.script.pop(0)

    async def stream_tools(
        self, messages: list[Message], tools: list[dict[str, Any]]
    ) -> AsyncIterator[str | AssistantTurn]:
        turn = await self.chat_tools(messages, tools)
        for word in (turn.content or "").split(" "):
            if word:
                yield word + " "
        yield turn

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if self.fail:
            raise AIError("fake provider failure")
        return [fake_embedding(t) for t in texts]
