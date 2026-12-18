from datetime import datetime

from fastapi import APIRouter, HTTPException, UploadFile
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pydantic import BaseModel, Field
from sqlalchemy import select

from src.db import DbSession, Document
from src.vectorstore import get_vectorstore

router = APIRouter(prefix="/documents", tags=["documents"])

splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)


class DocumentIn(BaseModel):
    title: str = Field(max_length=300)
    text: str = Field(min_length=1)


class DocumentOut(BaseModel):
    id: str
    title: str
    chunk_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class SearchHit(BaseModel):
    title: str
    document_id: str
    content: str
    score: float


def _ingest(db: DbSession, title: str, text: str) -> Document:
    doc = Document(title=title)
    db.add(doc)
    db.flush()  # assigns doc.id
    chunks = splitter.split_text(text)
    get_vectorstore().add_texts(
        chunks, metadatas=[{"document_id": doc.id, "title": title} for _ in chunks]
    )
    doc.chunk_count = len(chunks)
    db.commit()
    db.refresh(doc)
    return doc


@router.post("", response_model=DocumentOut, status_code=201)
def create_document(body: DocumentIn, db: DbSession):
    return _ingest(db, body.title, body.text)


@router.post("/upload", response_model=DocumentOut, status_code=201)
async def upload_document(file: UploadFile, db: DbSession):
    """Upload a plain-text or Markdown file."""
    try:
        text = (await file.read()).decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(400, "Only UTF-8 text files are supported")
    if not text.strip():
        raise HTTPException(400, "File is empty")
    return _ingest(db, file.filename or "upload", text)


@router.get("", response_model=list[DocumentOut])
def list_documents(db: DbSession):
    return db.scalars(select(Document).order_by(Document.created_at.desc())).all()


@router.get("/search", response_model=list[SearchHit])
def search(q: str, k: int = 4):
    results = get_vectorstore().similarity_search_with_score(q, k=k)
    return [
        SearchHit(
            title=d.metadata.get("title", ""),
            document_id=d.metadata.get("document_id", ""),
            content=d.page_content,
            score=score,
        )
        for d, score in results
    ]
