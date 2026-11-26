"""
Small, reproducible retrieval evaluation.

Usage:
  python backend/eval/evaluate.py
"""
import json
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import Settings
from app.rag import RagEngine


def main() -> None:
    cases_path = Path(__file__).with_name("cases.json")
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    engine = RagEngine(Settings())

    hits = 0
    for case in cases:
        results = engine.retrieve(case["question"])
        retrieved = " ".join(result["text"].lower() for result in results)
        hit = any(keyword.lower() in retrieved for keyword in case["expected_keywords"])
        hits += int(hit)
        print(f"{'PASS' if hit else 'FAIL'} | {case['question']}")

    recall = hits / len(cases) if cases else 0
    print(f"\nRetrieval hit@{engine.settings.rerank_top_k}: {recall:.1%} ({hits}/{len(cases)})")


if __name__ == "__main__":
    main()
