from datetime import datetime, timezone
from typing import Annotated
from uuid import uuid4

from fastapi import Depends
from sqlalchemy import DateTime, Integer, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from src.config import get_settings

settings = get_settings()

engine = create_engine(
    settings.sqlalchemy_url,
    # Neon suspends idle databases and drops idle connections: check before use.
    pool_pre_ping=True,
    pool_recycle=300,
    connect_args={"check_same_thread": False} if not settings.uses_postgres else {},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    pass


class Document(Base):
    """One row per ingested document. The chunks themselves live in Qdrant."""

    __tablename__ = "documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    title: Mapped[str] = mapped_column(String(300))
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


def init_db() -> None:
    """Create any missing tables. Fine for a prototype; use migrations later."""
    Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


DbSession = Annotated[Session, Depends(get_db)]
