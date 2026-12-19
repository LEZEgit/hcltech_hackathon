"""Documents added by the knowledge base admin. They exist only as chunks in Qdrant:
no original file is kept, and there is no other database."""

import hashlib
import logging

from langchain_core.documents import Document
from pydantic import BaseModel
from qdrant_client.models import FieldCondition, Filter, FilterSelector, MatchValue

from src.knowledge_base import SOURCE_UPLOAD, chunk_id, ensure_synced, splitter
from src.vectorstore import get_vectorstore

log = logging.getLogger(__name__)


class DuplicateDocument(ValueError):
    pass


class UploadedDocument(BaseModel):
    doc_id: str
    title: str
    pages: int


class Passage(BaseModel):
    page: int
    text: str


def _filter(**metadata: str) -> Filter:
    """Always limited to uploads, so the built-in articles can't be listed or deleted here."""
    wanted = {"source": SOURCE_UPLOAD, **metadata}
    return Filter(
        must=[
            FieldCondition(key=f"metadata.{key}", match=MatchValue(value=value))
            for key, value in wanted.items()
        ]
    )


def _stored_chunks(**metadata: str) -> list[dict]:
    """Metadata of every matching chunk."""
    ensure_synced()
    store = get_vectorstore()
    found, offset = [], None
    while True:
        points, offset = store.client.scroll(
            store.collection_name, scroll_filter=_filter(**metadata), limit=256, offset=offset
        )
        found += [p.payload["metadata"] for p in points]
        if offset is None:
            return found


def list_documents() -> list[UploadedDocument]:
    by_id = {
        m["doc_id"]: UploadedDocument(doc_id=m["doc_id"], title=m["title"], pages=m["pages"])
        for m in _stored_chunks()
    }
    return sorted(by_id.values(), key=lambda d: d.title.lower())


def add_document(title: str, pages: list[str]) -> UploadedDocument:
    if any(d.title == title for d in list_documents()):
        raise DuplicateDocument(f'"{title}" already exists. Delete it first to replace it.')

    doc_id = "U-" + hashlib.sha256("\f".join([title, *pages]).encode()).hexdigest()[:12]
    chunks = [
        Document(
            page_content=f"{title}\n{text}",
            metadata={
                "doc_id": doc_id,
                "title": title,
                "excerpt": text,
                "source": SOURCE_UPLOAD,
                "page": number,
                "pages": len(pages),
                "order": order,
            },
        )
        for number, page in enumerate(pages, start=1)
        for order, text in enumerate(splitter.split_text(page))
    ]
    try:
        # A dict, because text repeated in the document gives the same ID.
        by_id = {chunk_id(c): c for c in chunks}
        get_vectorstore().add_documents(list(by_id.values()), ids=list(by_id))
    except Exception:
        delete_document(doc_id)  # don't leave half a document behind
        raise
    log.info("added %s: %d pages, %d chunks", doc_id, len(pages), len(by_id))
    return UploadedDocument(doc_id=doc_id, title=title, pages=len(pages))


def get_passages(doc_id: str) -> list[Passage]:
    """The stored chunks in reading order: exactly the text the model can be given."""
    chunks = sorted(_stored_chunks(doc_id=doc_id), key=lambda m: (m["page"], m["order"]))
    return [Passage(page=m["page"], text=m["excerpt"]) for m in chunks]


def delete_document(doc_id: str) -> None:
    store = get_vectorstore()
    store.client.delete(
        store.collection_name, points_selector=FilterSelector(filter=_filter(doc_id=doc_id))
    )
    log.info("deleted %s", doc_id)
