import pytest
from fastapi.testclient import TestClient

from src import knowledge_base as kb
from src.main import app
from src.qa import pipeline
from src.qa.llm import Draft, Verdict

YES = Verdict(coverage="full", not_covered="", passage_ids=["P1"])
NO_ANSWER = {
    "status": "no_answer",
    "answer": "I don't have an answer for that.",
    "not_covered": "",
    "citations": [],
    "interpreted_as": "",
}


def ask(client, question="How do I reset my password?", **kwargs):
    return client.post("/ask", json={"question": question}, **kwargs)


def test_answer_has_citation_from_our_own_text(client, fake_llm):
    calls = fake_llm(YES, Draft(answer="Click it.", passage_ids=["P1"]))
    body = ask(client).json()
    assert body["status"] == "answered" and body["answer"] == "Click it."
    passage = calls["judge"]["P1"]
    assert body["citations"] == [
        {k: passage.metadata[k] for k in ("doc_id", "title", "excerpt")} | {"page": None}
    ]


def test_generator_only_sees_approved_passages(client, fake_llm):
    calls = fake_llm(
        Verdict(coverage="full", not_covered="", passage_ids=["P2"]), Draft(answer="A.", passage_ids=["P2"])
    )
    ask(client)
    assert len(calls["judge"]) == 5
    assert list(calls["generator"]) == ["P2"]


def test_insufficient_evidence_abstains_without_generating(client, fake_llm):
    calls = fake_llm(Verdict(coverage="none", not_covered="", passage_ids=["P1"]))
    assert ask(client).json() == NO_ANSWER
    assert "generator" not in calls


@pytest.mark.parametrize(
    "verdict, draft",
    [
        (Verdict(coverage="full", not_covered="", passage_ids=[]), None),
        (Verdict(coverage="full", not_covered="", passage_ids=["P99"]), None),  # invented label
        (YES, Draft(answer="Unsupported.", passage_ids=[])),
        (YES, Draft(answer="Unsupported.", passage_ids=["P2"])),  # not approved by the judge
        (YES, Draft(answer="  ", passage_ids=["P1"])),
    ],
)
def test_inconsistent_model_output_abstains(client, fake_llm, verdict, draft):
    fake_llm(verdict, draft)
    assert ask(client).json() == NO_ANSWER


@pytest.mark.parametrize("question", ["", "   ", "hi", "x" * 501, None, 5])
def test_invalid_question_rejected(client, question):
    assert ask(client, question).status_code == 422


def test_api_key_required():
    with TestClient(app) as anonymous:
        assert ask(anonymous).status_code == 401
        assert anonymous.get("/health").status_code == 200


def test_outage_is_an_error_not_an_abstention(client, monkeypatch, caplog):
    def fail(question):
        raise RuntimeError("secret-connection-string")

    monkeypatch.setattr(pipeline, "retrieve", fail)
    r = ask(client, "a private question", headers={"Origin": "http://localhost:3000"})
    assert r.status_code == 503
    assert "temporarily unavailable" in r.json()["detail"]
    assert r.headers["access-control-allow-origin"] == "http://localhost:3000"
    for private in ("secret-connection-string", "a private question"):
        assert private not in r.text + caplog.text


def test_failed_startup_sync_recovers_on_first_question(monkeypatch, fake_llm):
    real_sync = kb.sync_knowledge_base

    def down():
        raise ConnectionError

    monkeypatch.setattr(kb, "_synced", False)
    monkeypatch.setattr(kb, "sync_knowledge_base", down)
    fake_llm(YES, Draft(answer="A.", passage_ids=["P1"]))
    with TestClient(app, headers={"X-API-Key": "test-key"}) as client:
        assert client.get("/health").json() == {"status": "ok", "knowledge_base": "not_ready"}
        assert ask(client).status_code == 503
        monkeypatch.setattr(kb, "sync_knowledge_base", real_sync)
        assert ask(client).json()["status"] == "answered"
        assert client.get("/health").json()["knowledge_base"] == "ready"


def test_partial_answer_names_what_is_missing(client, fake_llm):
    verdict = Verdict(coverage="partial", passage_ids=["P1"], not_covered="removing members")
    fake_llm(verdict, Draft(answer="Invite them.", passage_ids=["P1"]))
    body = ask(client).json()
    assert (body["status"], body["not_covered"]) == ("partial", "removing members")
