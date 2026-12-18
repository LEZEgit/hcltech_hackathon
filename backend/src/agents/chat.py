"""The chat agent: an LLM with a document-search tool, built with LangGraph.

Conversation state is stored by a checkpointer, keyed by thread_id:
Postgres (Neon) when DATABASE_URL is set, otherwise in memory.
"""

import logging
from collections.abc import Iterator

from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain_core.messages import AIMessageChunk
from langchain_core.tools import tool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver

from src.config import get_settings
from src.vectorstore import get_vectorstore

log = logging.getLogger(__name__)

_checkpointer: BaseCheckpointSaver | None = None
_pool = None
_agent = None


@tool
def search_documents(query: str) -> str:
    """Search the user's uploaded documents and return the most relevant passages."""
    docs = get_vectorstore().similarity_search(query, k=4)
    if not docs:
        return "No matching documents."
    return "\n\n---\n\n".join(
        f"[{d.metadata.get('title', 'untitled')}]\n{d.page_content}" for d in docs
    )


TOOLS = [search_documents]


def open_checkpointer() -> None:
    """Called once at startup."""
    global _checkpointer, _pool
    s = get_settings()
    if not s.uses_postgres:
        _checkpointer = InMemorySaver()
        return

    from langgraph.checkpoint.postgres import PostgresSaver
    from psycopg.rows import dict_row
    from psycopg_pool import ConnectionPool

    _pool = ConnectionPool(
        s.psycopg_url,
        max_size=10,
        open=True,
        # Neon drops idle connections, so check each one before handing it out.
        check=ConnectionPool.check_connection,
        # prepare_threshold=None: Neon's pooled endpoint (PgBouncer) can't use prepared statements.
        kwargs={"autocommit": True, "prepare_threshold": None, "row_factory": dict_row},
    )
    _checkpointer = PostgresSaver(_pool)
    _checkpointer.setup()  # creates the checkpoint tables if missing


def close_checkpointer() -> None:
    if _pool is not None:
        _pool.close()


def get_agent():
    """Built on first use, so the app starts even before an LLM key is configured."""
    global _agent
    if _agent is None:
        s = get_settings()
        _agent = create_agent(
            model=init_chat_model(s.llm_model, max_tokens=16000),
            tools=TOOLS,
            system_prompt=s.system_prompt,
            checkpointer=_checkpointer,
        )
    return _agent


def _config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


def chat(message: str, thread_id: str) -> str:
    result = get_agent().invoke({"messages": [{"role": "user", "content": message}]}, _config(thread_id))
    return result["messages"][-1].text


def chat_stream(message: str, thread_id: str) -> Iterator[str]:
    """Yields the model's text as it is generated (tool calls are skipped)."""
    for chunk, _meta in get_agent().stream(
        {"messages": [{"role": "user", "content": message}]},
        _config(thread_id),
        stream_mode="messages",
    ):
        if isinstance(chunk, AIMessageChunk) and chunk.text:
            yield chunk.text
