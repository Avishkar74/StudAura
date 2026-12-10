"""Retrieval eval: does the embedding model put the right note in the top results?

Run:  python -m evals.retrieval            (uses the AI_* settings, e.g. Ollama)
      python -m evals.retrieval --fake     (offline hashing embedder, for a smoke test)

Reports recall@1, recall@3, recall@5 and MRR over evals/dataset.json. It uses the same chunking
as the app, so a change to chunking or to the embedding model shows up here.
"""

import argparse
import asyncio
import json
import math
from pathlib import Path
from typing import Any

from app.integrations.ai.base import Embedder
from app.services.ai_chunks import chunk_note

DATASET = Path(__file__).with_name("dataset.json")
KS = (1, 3, 5)


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))  # vectors are unit length


def reciprocal_rank(ranked: list[str], relevant: str) -> float:
    return 1 / (ranked.index(relevant) + 1) if relevant in ranked else 0.0


async def evaluate(embedder: Embedder, data: dict[str, Any]) -> dict[str, float]:
    chunk_owner: list[str] = []
    chunk_text: list[str] = []
    for note in data["notes"]:
        for chunk in chunk_note(f"<p>{note['text']}</p>"):
            chunk_owner.append(note["id"])
            chunk_text.append(chunk)
    chunk_vectors = await embedder.embed(chunk_text)
    questions = data["questions"]
    question_vectors = await embedder.embed([q["question"] for q in questions])

    hits = {k: 0 for k in KS}
    rr = 0.0
    for q, vector in zip(questions, question_vectors, strict=True):
        order = sorted(
            range(len(chunk_vectors)), key=lambda i: cosine(vector, chunk_vectors[i]), reverse=True
        )
        ranked: list[str] = []
        for i in order:  # first appearance of each note, best chunk first
            if chunk_owner[i] not in ranked:
                ranked.append(chunk_owner[i])
        for k in KS:
            hits[k] += q["relevant"] in ranked[:k]
        rr += reciprocal_rank(ranked, q["relevant"])
    n = len(questions)
    return {**{f"recall@{k}": hits[k] / n for k in KS}, "mrr": rr / n}


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fake", action="store_true")
    args = parser.parse_args()
    embedder: Embedder
    if args.fake:
        from app.integrations.ai.fake import FakeAIProvider

        embedder = FakeAIProvider()
    else:
        from app.api.deps import get_ai_provider

        embedder = get_ai_provider()
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    scores = await evaluate(embedder, data)
    print(
        f"model: {embedder.model}  notes: {len(data['notes'])}  questions: {len(data['questions'])}"
    )
    for name, value in scores.items():
        assert not math.isnan(value)
        print(f"{name:10s} {value:.3f}")


if __name__ == "__main__":
    asyncio.run(main())
