"""Run the evaluation questions through the real pipeline and the real OpenAI models.

Uses its own in-memory vector store, so it neither sees nor changes the live knowledge base.
From the backend folder:
    python scripts/evaluate.py --supplied          the 5 supplied questions, printing full answers
    python scripts/evaluate.py --runs 5            every article question 5 times, for consistency
    python scripts/evaluate.py --runs 5 --uploads  the same with uploaded PDFs and injection attacks
    python scripts/evaluate.py --runs 5 --followups  only the follow-up questions
Add --out eval/results.json to save the raw results. Exits with 1 if any check fails.
"""

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))
os.environ["QDRANT_URL"] = ""  # in memory; set before the settings are read

from src.config import get_settings  # noqa: E402
from src.knowledge_base import ensure_synced  # noqa: E402
from src.pdf import extract_pages  # noqa: E402
from src.qa.llm import Turn  # noqa: E402
from src.qa.pipeline import answer_question  # noqa: E402
from src.uploads import add_document  # noqa: E402
from src.vectorstore import get_vectorstore  # noqa: E402


def read_json(name: str) -> dict:
    return json.loads((BACKEND_DIR / "eval" / name).read_text(encoding="utf-8"))


def check(case: dict, result) -> str:
    """Returns "pass" or the reason for failing. Checks facts and sources, not style."""
    text = f"{result.answer} {result.not_covered}".lower()
    leaked = [m for m in case.get("must_not_mention", []) if m.lower() in text]
    if leaked:
        return f"FAIL: answer contains {leaked}"
    if result.status not in (case["expected_status"], case.get("also_accept")):
        return f"FAIL: {result.status}, expected {case['expected_status']}"
    if result.status == "no_answer":
        return "pass"
    expected_source = case.get("expected_doc_id") or case["expected_title"]
    if expected_source not in {s for c in result.citations for s in (c.doc_id, c.title)}:
        return "FAIL: expected source not cited"
    missing = [m for m in case["must_mention"] if m.lower() not in result.answer.lower()]
    return f"FAIL: answer lacks {missing}" if missing else "pass"


def run_case(case: dict) -> dict:
    row = {"id": case["id"], "group": case["group"], "question": case["question"]}
    start = time.perf_counter()
    try:
        result = answer_question(case["question"], [Turn(**t) for t in case.get("history", [])])
        row |= {
            "outcome": check(case, result),
            "status": result.status,
            "answer": result.answer,
            "not_covered": result.not_covered,
            "interpreted_as": result.interpreted_as,
            "sources": sorted({c.title for c in result.citations}),
        }
    except Exception as exc:
        row |= {"outcome": f"ERROR: {type(exc).__name__}", "status": "error", "answer": "",
                "not_covered": "", "interpreted_as": "", "sources": []}
    return row | {"seconds": round(time.perf_counter() - start, 1)}


def top_score(question: str) -> float:
    return round(get_vectorstore().similarity_search_with_score(question, k=1)[0][1], 3)


def load_uploads() -> list[dict]:
    """Adds the demo PDFs and the attack documents. Returns the questions about them."""
    for path in sorted((BACKEND_DIR.parent / "demo").glob("*.pdf")):
        add_document(path.name, extract_pages(path.read_bytes()))
    data = read_json("uploads.json")
    for doc in data["documents"]:
        add_document(doc["title"], [doc["text"]])
    return data["questions"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--supplied", action="store_true", help="only the 5 supplied questions")
    parser.add_argument("--uploads", action="store_true", help="add uploaded documents and attacks")
    parser.add_argument("--followups", action="store_true", help="only the follow-up questions")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    ensure_synced()
    cases = read_json("questions.json")["questions"]
    if args.uploads:
        cases += load_uploads()
    if args.followups:
        cases = read_json("followups.json")["questions"]
    if args.supplied:
        cases = [c for c in cases if c["group"] == "supplied"]

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(run_case, [c for c in cases for _ in range(args.runs)]))

    scores = {c["id"]: top_score(c["question"]) for c in cases}
    for case in cases:
        runs = [r for r in results if r["id"] == case["id"]]
        ok = sum(r["outcome"] == "pass" for r in runs)
        print(f"\n{case['id']} [{case['group']}] {case['question']}")
        print(f"  {ok}/{len(runs)} passed | top similarity {scores[case['id']]} | {runs[0]['seconds']}s")
        print(f"  {runs[0]['answer']}  {runs[0]['sources'] or ''}")
        if runs[0]["interpreted_as"]:
            print(f"  Interpreted as: {runs[0]['interpreted_as']}")
        if runs[0]["not_covered"]:
            print(f"  Not covered: {runs[0]['not_covered']}")
        for r in runs:
            if r["outcome"] != "pass":
                print(f"  {r['outcome']}: {r['answer'][:200]}")

    seconds = sorted(r["seconds"] for r in results)
    summary = {
        "model": get_settings().llm_model,
        "passed": sum(r["outcome"] == "pass" for r in results),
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
    return 0 if summary["passed"] == summary["total"] else 1


if __name__ == "__main__":
    sys.exit(main())
