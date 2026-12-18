import logging
from collections.abc import Iterator
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from src.agents import chat as agent

log = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["chat"])


class ChatIn(BaseModel):
    message: str = Field(min_length=1)
    # Send the same thread_id to continue a conversation; omit to start a new one.
    thread_id: str = Field(default_factory=lambda: str(uuid4()))


class ChatOut(BaseModel):
    thread_id: str
    reply: str


def _error_detail(exc: Exception) -> str:
    return f"Agent failed: {type(exc).__name__}: {exc}"


# Errors are turned into HTTPException here on purpose: an unhandled exception
# becomes a 500 without CORS headers, which the browser reports only as "Failed to fetch".
@router.post("", response_model=ChatOut)
def chat(body: ChatIn):
    try:
        reply = agent.chat(body.message, body.thread_id)
    except Exception as exc:
        log.exception("chat failed")
        raise HTTPException(status_code=502, detail=_error_detail(exc))
    return ChatOut(thread_id=body.thread_id, reply=reply)


@router.post("/stream")
def chat_stream(body: ChatIn):
    """Streams the reply as plain text. The thread id is in the X-Thread-Id header."""

    def generate() -> Iterator[str]:
        try:
            yield from agent.chat_stream(body.message, body.thread_id)
        except Exception as exc:
            log.exception("chat stream failed")
            yield f"\n[error] {_error_detail(exc)}"

    return StreamingResponse(
        generate(),
        media_type="text/plain; charset=utf-8",
        headers={"X-Thread-Id": body.thread_id, "Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
