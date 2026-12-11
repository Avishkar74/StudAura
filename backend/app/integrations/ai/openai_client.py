"""One adapter for every OpenAI-compatible endpoint (OpenAI, Gemini, Ollama) via the openai SDK."""

import base64
import math
from collections.abc import AsyncIterator
from typing import Any, cast

from openai import APIError, AsyncOpenAI
from pydantic import ValidationError

from app.integrations.ai.base import EMBED_DIM, AIError, AssistantTurn, Message, T, ToolCall


class OpenAICompatibleProvider:
    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        chat_model: str,
        embed_model: str,
        timeout: float,
        embed_dim: int = EMBED_DIM,
        vision_model: str = "",
    ) -> None:
        self._client = AsyncOpenAI(base_url=base_url, api_key=api_key, timeout=timeout)
        self._chat_model = chat_model
        self._vision_model = vision_model or chat_model
        self.model = embed_model
        self._dim = embed_dim

    async def parse(self, messages: list[Message], schema: type[T]) -> T:
        try:
            completion = await self._client.chat.completions.parse(
                model=self._chat_model,
                messages=messages,  # type: ignore[arg-type]
                response_format=schema,
                temperature=0.2,
            )
        except (APIError, ValidationError) as exc:
            # Do not chain: provider errors can echo the prompt, which holds note text.
            raise AIError(f"chat call failed ({type(exc).__name__})") from None
        parsed = completion.choices[0].message.parsed
        if parsed is None:
            raise AIError("the model did not return the requested structure")
        return parsed

    async def read_image(self, image: bytes, mime: str, instruction: str) -> str:
        url = f"data:{mime};base64,{base64.b64encode(image).decode()}"
        content = [
            {"type": "text", "text": instruction},
            {"type": "image_url", "image_url": {"url": url}},
        ]
        try:
            completion = await self._client.chat.completions.create(
                model=self._vision_model,
                messages=cast(Any, [{"role": "user", "content": content}]),
                temperature=0,
            )
        except APIError as exc:
            raise AIError(f"vision call failed ({type(exc).__name__})") from None
        return completion.choices[0].message.content or ""

    async def chat_tools(
        self, messages: list[Message], tools: list[dict[str, Any]]
    ) -> AssistantTurn:
        try:
            completion = await self._client.chat.completions.create(
                model=self._chat_model,
                messages=cast(Any, messages),
                tools=cast(Any, tools),
                tool_choice="auto",
                temperature=0.2,
            )
        except APIError as exc:
            raise AIError(f"chat call failed ({type(exc).__name__})") from None
        message = completion.choices[0].message
        calls = [
            ToolCall(id=c.id, name=c.function.name, arguments=c.function.arguments)
            for c in (message.tool_calls or [])
            if c.type == "function"
        ]
        return AssistantTurn(content=message.content, tool_calls=calls)

    async def stream_tools(
        self, messages: list[Message], tools: list[dict[str, Any]]
    ) -> AsyncIterator[str | AssistantTurn]:
        content: list[str] = []
        calls: dict[int, dict[str, str]] = {}
        try:
            stream = await self._client.chat.completions.create(
                model=self._chat_model,
                messages=cast(Any, messages),
                tools=cast(Any, tools),
                tool_choice="auto",
                temperature=0.2,
                stream=True,
            )
            async for chunk in stream:
                if not chunk.choices:
                    continue
                delta = chunk.choices[0].delta
                if delta.content:
                    content.append(delta.content)
                    yield delta.content
                for tc in delta.tool_calls or []:
                    # Tool calls arrive in pieces keyed by index: id and name first, then arguments.
                    slot = calls.setdefault(tc.index, {"id": "", "name": "", "arguments": ""})
                    slot["id"] = tc.id or slot["id"]
                    if tc.function is not None:
                        slot["name"] += tc.function.name or ""
                        slot["arguments"] += tc.function.arguments or ""
        except APIError as exc:
            raise AIError(f"chat call failed ({type(exc).__name__})") from None
        yield AssistantTurn(
            content="".join(content) or None,
            tool_calls=[
                ToolCall(id=s["id"] or f"call_{i}", name=s["name"], arguments=s["arguments"])
                for i, s in sorted(calls.items())
                if s["name"]
            ],
        )

    async def embed(self, texts: list[str]) -> list[list[float]]:
        try:
            response = await self._client.embeddings.create(
                model=self.model, input=texts, dimensions=self._dim
            )
        except APIError as exc:
            raise AIError(f"embedding call failed ({type(exc).__name__})") from None
        vectors = [item.embedding for item in sorted(response.data, key=lambda d: d.index)]
        if len(vectors) != len(texts) or any(len(v) != self._dim for v in vectors):
            raise AIError(f"the embedding model must return {self._dim} dimensions")
        return [_unit(v) for v in vectors]


def _unit(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / norm for x in vector]
