import json
import logging
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, StringConstraints

from src.qa import pipeline
from src.qa.llm import Turn

log = logging.getLogger(__name__)

router = APIRouter(tags=["questions"])

Question = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=3, max_length=pipeline.MAX_QUESTION),
]

UNAVAILABLE = "The assistant is temporarily unavailable. Please try again in a moment."


class AskIn(BaseModel):
    question: Question
    # Earlier turns, oldest first. Kept by the browser: the server stores no conversations.
    history: list[Turn] = Field(default=[], max_length=3)


def _log_failure(exc: Exception) -> None:
    # Only the type: the message or traceback could contain the question or connection details.
    log.error("ask failed: %s", type(exc).__name__)


# Failures become an HTTPException on purpose: an unhandled exception is a 500 without CORS
# headers, which the browser reports only as "Failed to fetch".
@router.post("/ask", response_model=pipeline.Answer)
def ask(body: AskIn):
    try:
        return pipeline.answer_question(body.question, body.history)
    except Exception as exc:
        _log_failure(exc)
        raise HTTPException(status_code=503, detail=UNAVAILABLE)


@router.post("/ask/stream")
def ask_stream(body: AskIn):
    """The same answer as newline-delimited JSON events: `stage`, `delta`, then `done` or `error`.

    The 200 status is sent before the work starts, so later failures arrive as an `error` event."""

    def lines() -> Iterator[str]:
        try:
            for event in pipeline.answer_events(body.question, body.history):
                yield event.model_dump_json() + "\n"
        except Exception as exc:
            _log_failure(exc)
            yield json.dumps({"type": "error", "message": UNAVAILABLE}) + "\n"

    return StreamingResponse(
        lines(), media_type="application/x-ndjson", headers={"Cache-Control": "no-store"}
    )
