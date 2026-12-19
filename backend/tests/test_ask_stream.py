import json

import pytest

from src.qa import llm
from src.qa.llm import Draft, Verdict

YES = Verdict(coverage="full", not_covered="", passage_ids=["P1"])


def stream(client, question="How do I reset my password?"):
    r = client.post("/ask/stream", json={"question": question})
    assert r.status_code == 200
    return [json.loads(line) for line in r.text.splitlines()]


def test_streams_stages_then_text_then_result(client, fake_llm):
    fake_llm(YES, Draft(passage_ids=["P1"], answer="Click it."))
    events = stream(client)
    assert [e["stage"] for e in events if e["type"] == "stage"] == ["searching", "checking", "writing"]
    deltas = [e["text"] for e in events if e["type"] == "delta"]
    assert len(deltas) > 1 and "".join(deltas) == "Click it."
    assert events[-1]["type"] == "done"
    assert events[-1]["result"]["answer"] == "Click it."
    assert events[-1]["result"]["citations"]


@pytest.mark.parametrize(
    "verdict, draft",
    [
        (Verdict(coverage="none", not_covered="", passage_ids=[]), None),
        (YES, Draft(passage_ids=[], answer="Unsupported.")),
        (YES, Draft(passage_ids=["P2"], answer="Unsupported.")),
    ],
)
def test_unsupported_text_is_never_streamed(client, fake_llm, verdict, draft):
    fake_llm(verdict, draft)
    events = stream(client)
    assert not [e for e in events if e["type"] == "delta"]
    assert events[-1]["result"]["status"] == "no_answer"


def test_failure_midway_ends_with_error_event(client, fake_llm, monkeypatch):
    fake_llm(YES)

    def cut_off(question, passages):
        yield Draft(passage_ids=["P1"], answer="Click")
        raise RuntimeError("secret")

    monkeypatch.setattr(llm, "stream_draft", cut_off)
    events = stream(client)
    assert [e["type"] for e in events][-2:] == ["delta", "error"]
    assert "secret" not in json.dumps(events)


def test_stream_validates_question_and_key(client):
    assert client.post("/ask/stream", json={"question": ""}).status_code == 422
    r = client.post("/ask/stream", json={"question": "Hello there"}, headers={"X-API-Key": "no"})
    assert r.status_code == 401
