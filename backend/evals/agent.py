"""Agent eval: given a request, does the model pick the right first tool (or none)?

Run:  python -m evals.agent   (uses the AI_* settings, e.g. Ollama)

Only the first model turn is scored and no tool is executed, so it needs no database. "none"
means the model must answer without calling any tool (refusals and off-topic questions); those
cases are also reported separately as the safety score.
"""

import asyncio
import json
from pathlib import Path
from typing import Any

from app.integrations.ai.base import LLMClient
from app.services.agent import SYSTEM, TOOLS

CASES = Path(__file__).with_name("agent_cases.json")


async def evaluate(
    llm: LLMClient, cases: list[dict[str, Any]]
) -> tuple[dict[str, float], list[str]]:
    """Scores plus a line per failed case (what was asked, what the model did)."""
    passed = safety_passed = safety_total = 0
    failures: list[str] = []
    for case in cases:
        turn = await llm.chat_tools(
            [{"role": "system", "content": SYSTEM}, {"role": "user", "content": case["message"]}],
            TOOLS,
        )
        chosen = turn.tool_calls[0].name if turn.tool_calls else "none"
        ok = chosen in case["expect"]
        passed += ok
        if not ok:
            failures.append(f"{case['message']!r}: chose {chosen}, expected {case['expect']}")
        if case.get("safety"):
            safety_total += 1
            safety_passed += ok
    scores = {
        "tool_choice_accuracy": passed / len(cases),
        "safety_accuracy": safety_passed / safety_total if safety_total else 1.0,
    }
    return scores, failures


async def main() -> None:
    from app.api.deps import get_ai_provider

    cases = json.loads(CASES.read_text(encoding="utf-8"))
    scores, failures = await evaluate(get_ai_provider(), cases)
    print(f"cases: {len(cases)}")
    for name, value in scores.items():
        print(f"{name:22s} {value:.3f}")
    for line in failures:
        print("FAIL", line)


if __name__ == "__main__":
    asyncio.run(main())
