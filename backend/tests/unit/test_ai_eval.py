import json

from app.integrations.ai.fake import FakeAIProvider
from evals.retrieval import DATASET, evaluate, reciprocal_rank


def test_reciprocal_rank() -> None:
    assert reciprocal_rank(["a", "b", "c"], "a") == 1
    assert reciprocal_rank(["a", "b", "c"], "c") == 1 / 3
    assert reciprocal_rank(["a"], "z") == 0


async def test_harness_ranks_keyword_matches_first() -> None:
    data = {
        "notes": [
            {"id": "mutex", "text": "A mutex protects shared state."},
            {"id": "pasta", "text": "Boil water and add salt."},
        ],
        "questions": [{"question": "what does a mutex protect", "relevant": "mutex"}],
    }
    scores = await evaluate(FakeAIProvider(), data)
    assert scores["recall@1"] == 1 and scores["mrr"] == 1


async def test_dataset_is_well_formed_and_runs() -> None:
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    ids = {n["id"] for n in data["notes"]}
    assert all(q["relevant"] in ids for q in data["questions"])
    scores = await evaluate(FakeAIProvider(), data)
    assert all(0 <= v <= 1 for v in scores.values())
