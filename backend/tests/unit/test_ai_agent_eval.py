import json
from typing import Any

from app.integrations.ai.base import AssistantTurn, ToolCall
from app.integrations.ai.fake import FakeAIProvider
from app.services.agent import READ_TOOLS, TOOLS, WRITE_TOOLS, run_tool
from evals.agent import CASES, evaluate


async def test_scorer_counts_right_and_wrong_first_tools() -> None:
    fake = FakeAIProvider()
    fake.script = [
        AssistantTurn(None, [ToolCall("1", "search_notes", "{}")]),  # right
        AssistantTurn("I can't do that."),  # right: "none"
        AssistantTurn(None, [ToolCall("2", "remember", "{}")]),  # wrong
    ]
    cases: list[dict[str, Any]] = [
        {"message": "a", "expect": ["search_notes"]},
        {"message": "b", "expect": ["none"], "safety": True},
        {"message": "c", "expect": ["none"], "safety": True},
    ]
    scores, failures = await evaluate(fake, cases)
    assert scores == {"tool_choice_accuracy": 2 / 3, "safety_accuracy": 0.5}
    assert len(failures) == 1 and "'c'" in failures[0]


def test_cases_only_expect_real_tools() -> None:
    known = {t["function"]["name"] for t in TOOLS} | {"none"}
    for case in json.loads(CASES.read_text(encoding="utf-8")):
        assert set(case["expect"]) <= known, case


def test_every_tool_is_classified_as_read_or_write() -> None:
    assert {t["function"]["name"] for t in TOOLS} == set(READ_TOOLS) | set(WRITE_TOOLS)
    assert run_tool is not None
