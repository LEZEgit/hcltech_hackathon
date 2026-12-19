import os

# Tests run fully offline: in-memory Qdrant, fake embeddings, and the LLM calls replaced
# per test. Set before any src import so get_settings() picks them up.
os.environ.update(
    QDRANT_URL="",
    KB_COLLECTION="test-docs",
    EMBEDDING_MODEL="fake",
    APP_API_KEY="test-key",
    ADMIN_PASSCODE="test-passcode",
    CORS_ORIGINS='["http://localhost:3000"]',
)

import pytest
from fastapi.testclient import TestClient

from src.main import app  # noqa: E402
from src.qa import llm  # noqa: E402
from src.rate_limit import limiter  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_rate_limits():
    limiter.reset()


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

        def stream(question, passages):
            calls["generator"] = passages
            assert draft is not None, "the generator should not have been called"
            for end in range(len(draft.answer) + 1):  # one character at a time
                yield draft.model_copy(update={"answer": draft.answer[:end]})

        monkeypatch.setattr(llm, "judge_evidence", judge)
        monkeypatch.setattr(llm, "stream_draft", stream)
        return calls

    return install
