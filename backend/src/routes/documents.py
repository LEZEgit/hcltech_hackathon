"""Document management for the knowledge base admin. Every endpoint needs the passcode."""

import logging
from pathlib import PurePath

from fastapi import APIRouter, HTTPException, UploadFile

from src import uploads
from src.pdf import MAX_BYTES, PdfError, extract_pages

log = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["documents"])

MAX_TITLE = 120


def _unavailable(action: str, exc: Exception) -> HTTPException:
    log.error("%s failed: %s", action, type(exc).__name__)
    return HTTPException(503, "The knowledge base is temporarily unavailable. Please try again.")


def _title(filename: str | None) -> str:
    """The file name without folders or control characters. It is shown, and sent to the model."""
    name = PurePath((filename or "").replace("\\", "/")).name
    return "".join(c for c in name if c.isprintable()).strip()[:MAX_TITLE] or "Untitled.pdf"


@router.get("", response_model=list[uploads.UploadedDocument])
def list_documents():
    try:
        return uploads.list_documents()
    except Exception as exc:
        raise _unavailable("list", exc)


@router.post("", response_model=uploads.UploadedDocument, status_code=201)
def upload_document(file: UploadFile):
    data = file.file.read(MAX_BYTES + 1)  # one byte over is enough to know it is too big
    try:
        return uploads.add_document(_title(file.filename), extract_pages(data))
    except PdfError as exc:
        raise HTTPException(400, str(exc))
    except uploads.DuplicateDocument as exc:
        raise HTTPException(409, str(exc))
    except Exception as exc:
        raise _unavailable("upload", exc)


@router.get("/{doc_id}", response_model=list[uploads.Passage])
def get_document_text(doc_id: str):
    try:
        passages = uploads.get_passages(doc_id)
    except Exception as exc:
        raise _unavailable("read", exc)
    if not passages:
        raise HTTPException(404, "Document not found.")
    return passages


@router.delete("/{doc_id}", status_code=204)
def delete_document(doc_id: str):
    try:
        uploads.delete_document(doc_id)
    except Exception as exc:
        raise _unavailable("delete", exc)
