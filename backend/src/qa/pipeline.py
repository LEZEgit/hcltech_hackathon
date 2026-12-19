"""The core workflow: retrieve -> judge -> generate, or abstain."""

import logging
from typing import Literal

from pydantic import BaseModel

from src.config import get_settings
from src.knowledge_base import ensure_synced
from src.qa import llm
from src.vectorstore import get_vectorstore

log = logging.getLogger(__name__)

NO_ANSWER = "I don't have an answer for that."


class Citation(BaseModel):
    doc_id: str
    title: str
    excerpt: str


class Answer(BaseModel):
    status: Literal["answered", "no_answer"]
    answer: str
    citations: list[Citation] = []


def retrieve(question: str) -> llm.Passages:
    """The most similar chunks, labelled P1, P2, ... There is deliberately no score cut-off:
    similarity shows that a chunk is on topic, not that it answers the question."""
    ensure_synced()
    docs = get_vectorstore().similarity_search(question, k=get_settings().retrieval_k)
    return {f"P{i}": doc for i, doc in enumerate(docs, start=1)}


def _select(passages: llm.Passages, labels: list[str]) -> llm.Passages:
    """Keeps only labels that were really offered: the model may invent one."""
    return {label: doc for label, doc in passages.items() if label in labels}


def _abstain(stage: str) -> Answer:
    log.info("no answer: stopped at %s", stage)
    return Answer(status="no_answer", answer=NO_ANSWER)


def answer_question(question: str) -> Answer:
    """Raises if an external service fails: an outage must not look like "not in the docs"."""
    candidates = retrieve(question)
    if not candidates:
        return _abstain("retrieval")

    verdict = llm.judge_evidence(question, candidates)
    evidence = _select(candidates, verdict.passage_ids)
    if not verdict.sufficient or not evidence:
        return _abstain("judge")

    draft = llm.generate_answer(question, evidence)
    used = _select(evidence, draft.passage_ids)
    if not draft.answer.strip() or not used:
        return _abstain("generator")

    log.info("answered from %s", sorted({d.metadata["doc_id"] for d in used.values()}))
    return Answer(
        status="answered",
        answer=draft.answer.strip(),
        # Excerpts come from our own data, never from the model, so a quote can't be made up.
        citations=[
            Citation(
                doc_id=d.metadata["doc_id"],
                title=d.metadata["title"],
                excerpt=d.metadata["excerpt"],
            )
            for d in used.values()
        ],
    )
