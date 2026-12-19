"""The core workflow: retrieve -> judge -> generate, or abstain."""

import logging
from collections.abc import Iterator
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
    page: int | None = None  # only uploaded PDFs have pages


class Answer(BaseModel):
    status: Literal["answered", "partial", "no_answer"]
    answer: str
    not_covered: str = ""  # for "partial": the part of the question the docs don't answer
    citations: list[Citation] = []


class Stage(BaseModel):
    type: Literal["stage"] = "stage"
    stage: Literal["searching", "checking", "writing"]


class Delta(BaseModel):
    """The next piece of the answer text."""

    type: Literal["delta"] = "delta"
    text: str


class Done(BaseModel):
    """Always the last event. Its result replaces the text streamed so far."""

    type: Literal["done"] = "done"
    result: Answer


def retrieve(question: str) -> llm.Passages:
    """The most similar chunks, labelled P1, P2, ... There is deliberately no score cut-off:
    similarity shows that a chunk is on topic, not that it answers the question."""
    ensure_synced()
    docs = get_vectorstore().similarity_search(question, k=get_settings().retrieval_k)
    return {f"P{i}": doc for i, doc in enumerate(docs, start=1)}


def _select(passages: llm.Passages, labels: list[str]) -> llm.Passages:
    """Keeps only labels that were really offered: the model may invent one."""
    return {label: doc for label, doc in passages.items() if label in labels}


def _abstain(stage: str) -> Done:
    log.info("no answer: stopped at %s", stage)
    return Done(result=Answer(status="no_answer", answer=NO_ANSWER))


def answer_events(question: str) -> Iterator[Stage | Delta | Done]:
    """Runs the workflow, reporting progress. No answer text is sent until the judge has
    approved the evidence and the generator has cited an approved passage.

    Raises if an external service fails: an outage must not look like "not in the docs"."""
    yield Stage(stage="searching")
    candidates = retrieve(question)
    if not candidates:
        yield _abstain("retrieval")
        return

    yield Stage(stage="checking")
    verdict = llm.judge_evidence(question, candidates)
    evidence = _select(candidates, verdict.passage_ids)
    if verdict.coverage == "none" or not evidence:
        yield _abstain("judge")
        return

    yield Stage(stage="writing")
    used: llm.Passages = {}
    sent = ""
    for draft in llm.stream_draft(question, evidence):
        used = _select(evidence, draft.passage_ids)
        if used and draft.answer.strip() and draft.answer != sent:
            yield Delta(text=draft.answer.removeprefix(sent))
            sent = draft.answer
    if not sent:
        yield _abstain("generator")
        return

    log.info("answered from %s", sorted({d.metadata["doc_id"] for d in used.values()}))
    # Excerpts come from our own data, never from the model, so a quote can't be made up.
    citations = [
        Citation(
            doc_id=d.metadata["doc_id"],
            title=d.metadata["title"],
            excerpt=d.metadata["excerpt"],
            page=d.metadata.get("page"),
        )
        for d in used.values()
    ]
    partial = verdict.coverage == "partial"
    yield Done(
        result=Answer(
            status="partial" if partial else "answered",
            answer=sent.strip(),
            not_covered=verdict.not_covered.strip() if partial else "",
            citations=citations,
        )
    )


def answer_question(question: str) -> Answer:
    """The same workflow without streaming: only the final result."""
    *_, done = answer_events(question)
    return done.result
