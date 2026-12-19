import pytest

from src.qa import llm, pipeline
from src.qa.llm import Draft, Verdict

YES = Verdict(coverage="full", passage_ids=["P1"], not_covered="")
HISTORY = [{"question": "Limits on Growth?", "answer": "SECRET EARLIER ANSWER"}]


@pytest.fixture
def seen(monkeypatch, fake_llm):
    """Records the question each step is given. The rewriter returns seen["rewrite_to"]."""
    seen = {"rewrite_to": "Limits on Enterprise?"}
    fake_llm(YES, Draft(passage_ids=["P1"], answer="300."))
    judge, retrieve = llm.judge_evidence, pipeline.retrieve

    def rewrite(question, history):
        seen["history"] = history
        return seen["rewrite_to"]

    monkeypatch.setattr(llm, "rewrite_question", rewrite)
    monkeypatch.setattr(pipeline, "retrieve", lambda q: seen.update(retrieve=q) or retrieve(q))
    monkeypatch.setattr(llm, "judge_evidence", lambda q, p: seen.update(judge=q) or judge(q, p))
    return seen


def ask(client, question="And for Enterprise?", history=HISTORY):
    return client.post("/ask", json={"question": question, "history": history})


def test_rewritten_question_is_searched_judged_and_reported(client, seen):
    body = ask(client).json()
    assert seen["retrieve"] == seen["judge"] == body["interpreted_as"] == "Limits on Enterprise?"


def test_no_history_means_no_rewrite(client, seen):
    body = ask(client, history=[]).json()
    assert "history" not in seen and seen["judge"] == "And for Enterprise?"
    assert body["interpreted_as"] == ""


def test_unchanged_question_is_not_reported(client, seen):
    seen["rewrite_to"] = "And for Enterprise?"
    assert ask(client).json()["interpreted_as"] == ""


@pytest.mark.parametrize("bad", ["", "  ", "x" * 501])
def test_unusable_rewrite_falls_back_to_the_original(client, seen, bad):
    seen["rewrite_to"] = bad
    ask(client)
    assert seen["judge"] == "And for Enterprise?"


@pytest.mark.parametrize(
    "history",
    [HISTORY * 4, [{"question": "x" * 501, "answer": ""}], [{"question": "a", "answer": "x" * 2001}], "no"],
)
def test_invalid_history_is_rejected(client, history):
    assert ask(client, history=history).status_code == 422
