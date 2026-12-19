"""Run the evaluation questions through the real pipeline (real Qdrant settings, real OpenAI).

From the backend folder:
    python scripts/evaluate.py --supplied          the 5 supplied questions, printing full answers
    python scripts/evaluate.py --runs 3            every question 3 times, to measure consistency
Add --out eval/results.json to save the raw results. Exits with 1 if any check fails.
"""

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from src.config import get_settings  # noqa: E402
from src.knowledge_base import ensure_synced  # noqa: E402
from src.qa.pipeline import answer_question  # noqa: E402
from src.vectorstore import get_vectorstore  # noqa: E402


def check(case: dict, result) -> str:
    """Returns "pass" or the reason for failing. Checks facts and sources, not style."""
    if case["expected_doc_id"] is None:
        return "pass" if result.status == "no_answer" else "FAIL: answered, should abstain"
    if result.status == "no_answer":
        return "FAIL: abstained, should answer"
    if case["expected_doc_id"] not in {c.doc_id for c in result.citations}:
        return "FAIL: expected source not cited"
    missing = [m for m in case["must_mention"] if m.lower() not in result.answer.lower()]
    return f"FAIL: answer lacks {missing}" if missing else "pass"


def run_case(case: dict) -> dict:
    start = time.perf_counter()
    try:
        result = answer_question(case["question"])
        outcome, status, answer = check(case, result), result.status, result.answer
        sources = sorted({c.doc_id for c in result.citations})
    except Exception as exc:
        outcome, status, answer, sources = f"ERROR: {type(exc).__name__}", "error", "", []
    return {
        "id": case["id"], "group": case["group"], "question": case["question"],
        "outcome": outcome, "status": status, "answer": answer, "sources": sources,
        "seconds": round(time.perf_counter() - start, 1),
    }


def top_score(question: str) -> float:
    return round(get_vectorstore().similarity_search_with_score(question, k=1)[0][1], 3)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--supplied", action="store_true", help="only the 5 supplied questions")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    cases = json.loads((BACKEND_DIR / "eval" / "questions.json").read_text(encoding="utf-8"))["questions"]
    if args.supplied:
        cases = [c for c in cases if c["group"] == "supplied"]

    ensure_synced()
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(run_case, [c for c in cases for _ in range(args.runs)]))

    passed = sum(r["outcome"] == "pass" for r in results)
    scores = {c["id"]: top_score(c["question"]) for c in cases}
    for case in cases:
        runs = [r for r in results if r["id"] == case["id"]]
        ok = sum(r["outcome"] == "pass" for r in runs)
        print(f"\n{case['id']} [{case['group']}] {case['question']}")
        print(f"  {ok}/{len(runs)} passed | top similarity {scores[case['id']]} | {runs[0]['seconds']}s")
        print(f"  {runs[0]['answer']}  {runs[0]['sources'] or ''}")
        for r in runs:
            if r["outcome"] != "pass":
                print(f"  {r['outcome']}: {r['answer'][:200]}")

    seconds = sorted(r["seconds"] for r in results)
    summary = {
        "model": get_settings().llm_model,
        "passed": passed,
        "total": len(results),
        "median_seconds": seconds[len(seconds) // 2],
        "max_seconds": seconds[-1],
    }
    print(f"\n{summary}")
    if args.out:
        args.out.write_text(
            json.dumps({"summary": summary, "top_similarity": scores, "results": results}, indent=2),
            encoding="utf-8",
        )
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
