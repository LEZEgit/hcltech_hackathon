import os

# Tests run fully offline: SQLite in memory, Qdrant in memory, fake embeddings.
# Set before any src import so get_settings() picks them up.
os.environ.update(
    DATABASE_URL="sqlite:///:memory:",
    QDRANT_URL="",
    EMBEDDING_MODEL="fake",
    APP_API_KEY="test-key",
)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool

import src.db as db

# One shared connection, so the in-memory SQLite database survives across sessions.
db.engine = db.create_engine(
    "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
)
db.SessionLocal.configure(bind=db.engine)

from src.main import app  # noqa: E402


@pytest.fixture
def client():
    with TestClient(app, headers={"X-API-Key": "test-key"}) as c:
        yield c
