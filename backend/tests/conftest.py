import os

# Tests run fully offline: in-memory Qdrant, fake embeddings, and the LLM calls replaced
# per test. Set before any src import so get_settings() picks them up.
os.environ.update(
    QDRANT_URL="",
    KB_COLLECTION="test-docs",
    EMBEDDING_MODEL="fake",
    APP_API_KEY="test-key",
    CORS_ORIGINS='["http://localhost:3000"]',
)

import pytest
from fastapi.testclient import TestClient

from src.main import app  # noqa: E402
from src.qa import llm  # noqa: E402


@pytest.fixture
def client():
    with TestClient(app, headers={"X-API-Key": "test-key"}) as c:
        yield c


@pytest.fixture
def fake_llm(monkeypatch):
    """Sets what the judge and generator return, and records the passages each one was given."""
    calls = {}

    def install(verdict: llm.Verdict, draft: llm.Draft | None = None):
        def judge(question, passages):
            calls["judge"] = passages
            return verdict

        def generate(question, passages):
            calls["generator"] = passages
            assert draft is not None, "the generator should not have been called"
            return draft

        monkeypatch.setattr(llm, "judge_evidence", judge)
        monkeypatch.setattr(llm, "generate_answer", generate)
        return calls

    return install
