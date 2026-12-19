"""Loads the built-in articles and keeps their chunks in Qdrant in step with the file.

Documents uploaded by the admin are in the same collection, marked with SOURCE_UPLOAD, and
are left alone here. See uploads.py."""

import json
import logging
from functools import lru_cache
from pathlib import Path
from threading import Lock
from uuid import NAMESPACE_URL, uuid5

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pydantic import BaseModel, Field

from src.config import get_settings
from src.vectorstore import get_vectorstore

log = logging.getLogger(__name__)

SOURCE_BUILT_IN = "built_in"
SOURCE_UPLOAD = "upload"

# Splits at paragraph, sentence, line, then word boundaries. Sentences come before lines because
# PDF text has a line break wherever the page wrapped. 400 characters is two to four
# sentences: small enough for a precise citation, large enough to keep a fact in context.
splitter = RecursiveCharacterTextSplitter(
    chunk_size=400,
    chunk_overlap=100,
    separators=["\n\n", ".\n", ". ", "\n", " ", ""],
    keep_separator="end",
)

_sync_lock = Lock()
_synced = False


class Article(BaseModel):
    doc_id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    content: str = Field(min_length=1)


def load_articles(path: Path) -> list[Article]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [Article.model_validate(doc) for doc in data["docs"]]


def chunk_article(article: Article) -> list[Document]:
    """The title is part of the embedded text, so a chunk keeps its topic."""
    return [
        Document(
            page_content=f"{article.title}\n{text}",
            metadata={
                "doc_id": article.doc_id,
                "title": article.title,
                "excerpt": text,
                "source": SOURCE_BUILT_IN,
            },
        )
        for text in splitter.split_text(article.content)
    ]


def chunk_id(chunk: Document) -> str:
    """Derived from the content, so an edited chunk gets a new ID and is embedded again."""
    return str(uuid5(NAMESPACE_URL, f"{chunk.metadata['doc_id']}\n{chunk.page_content}"))


@lru_cache
def _wanted_chunks() -> dict[str, Document]:
    articles = load_articles(get_settings().docs_path)
    return {chunk_id(c): c for article in articles for c in chunk_article(article)}


def sync_knowledge_base() -> None:
    """Add missing article chunks and delete stale ones. A restart with unchanged articles
    embeds nothing. Uploaded documents are never touched."""
    store = get_vectorstore()
    wanted = _wanted_chunks()

    stored: set[str] = set()
    offset = None
    while True:
        points, offset = store.client.scroll(
            store.collection_name, limit=256, offset=offset, with_payload=["metadata.source"]
        )
        stored.update(
            str(p.id)
            for p in points
            if ((p.payload or {}).get("metadata") or {}).get("source") != SOURCE_UPLOAD
        )
        if offset is None:
            break

    new = [cid for cid in wanted if cid not in stored]
    stale = [cid for cid in stored if cid not in wanted]
    if new:
        store.add_documents([wanted[cid] for cid in new], ids=new)
    if stale:
        store.delete(stale)
    log.info("knowledge base synced: %d chunks, %d added, %d deleted", len(wanted), len(new), len(stale))


def ensure_synced() -> None:
    """Sync once per process. A failed sync is tried again on the next call, so an
    outage during startup heals itself without a restart."""
    global _synced
    if _synced:
        return
    with _sync_lock:
        if not _synced:
            sync_knowledge_base()
            _synced = True


def is_ready() -> bool:
    return _synced
