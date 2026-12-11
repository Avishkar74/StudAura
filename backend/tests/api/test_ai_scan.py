"""Scan notes: a photo of notes becomes text through the AI provider; nothing is stored."""

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.ai import SCAN_MAX_BYTES
from app.integrations.ai.fake import FakeAIProvider
from tests.api.helpers import Actor
from tests.api.test_ai import AI, opt_in

JPEG = b"\xff\xd8\xff\xe0fake-jpeg-bytes"


def post(client: httpx.AsyncClient, who: Actor, body: bytes, mime: str = "image/jpeg"):  # type: ignore[no-untyped-def]
    return client.post(f"{AI}/scan-notes", content=body, headers={**who.h, "Content-Type": mime})


async def test_reads_the_photo_into_text(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    fake_ai.image_text = "  Mutex\n- one holder at a time  "
    resp = await post(auth_client, alice, JPEG)
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"text": "Mutex\n- one holder at a time"}
    assert fake_ai.images == [("image/jpeg", len(JPEG))]


async def test_needs_consent(
    auth_client: httpx.AsyncClient, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    resp = await post(auth_client, alice, JPEG)
    assert resp.status_code == 403
    assert fake_ai.images == []


async def test_rejects_bad_input_without_calling_the_model(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    assert (await post(auth_client, alice, b"%PDF", "application/pdf")).status_code == 415
    assert (await post(auth_client, alice, b"")).status_code == 422
    big = await post(auth_client, alice, b"x" * (SCAN_MAX_BYTES + 1))
    assert big.status_code == 413
    assert fake_ai.images == []


async def test_no_text_and_provider_failure(
    auth_client: httpx.AsyncClient, session: AsyncSession, alice: Actor, fake_ai: FakeAIProvider
) -> None:
    await opt_in(auth_client, alice, session)
    fake_ai.image_text = "NO_TEXT"
    nothing = await post(auth_client, alice, JPEG, "image/png")
    assert nothing.status_code == 422
    assert nothing.json()["error"]["code"] == "NO_TEXT_FOUND"
    fake_ai.fail = True
    assert (await post(auth_client, alice, JPEG)).status_code == 502
