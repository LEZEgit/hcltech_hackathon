import logging
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints

from src.qa.pipeline import Answer, answer_question

log = logging.getLogger(__name__)

router = APIRouter(tags=["questions"])

Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class AskIn(BaseModel):
    question: Question


# Failures become an HTTPException on purpose: an unhandled exception is a 500 without CORS
# headers, which the browser reports only as "Failed to fetch".
@router.post("/ask", response_model=Answer)
def ask(body: AskIn):
    try:
        return answer_question(body.question)
    except Exception as exc:
        # Only the type: the message or traceback could contain the question or connection details.
        log.error("ask failed: %s", type(exc).__name__)
        raise HTTPException(
            status_code=503,
            detail="The assistant is temporarily unavailable. Please try again in a moment.",
        )
