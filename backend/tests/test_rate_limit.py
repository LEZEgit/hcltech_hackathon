from src.config import get_settings
from src.qa.llm import Verdict
from src.rate_limit import WINDOW_SECONDS, RateLimiter

NONE = Verdict(coverage="none", passage_ids=[], not_covered="")


def ask(client, forwarded_for):
    return client.post(
        "/ask", json={"question": "Hello there"}, headers={"X-Forwarded-For": forwarded_for}
    )


def test_client_is_blocked_after_limit_and_others_are_not(client, fake_llm, monkeypatch):
    monkeypatch.setattr(get_settings(), "ask_limit_per_client", 2)
    fake_llm(NONE)
    # The changing first entries are what a client could fake; only the last one counts.
    assert [ask(client, f"fake-{i}, 1.1.1.1").status_code for i in range(3)] == [200, 200, 429]
    blocked = ask(client, "1.1.1.1")
    assert int(blocked.headers["retry-after"]) > 0 and "try again" in blocked.json()["detail"]
    assert ask(client, "2.2.2.2").status_code == 200


def test_total_limit_applies_across_clients(client, fake_llm, monkeypatch):
    monkeypatch.setattr(get_settings(), "ask_limit_total", 2)
    fake_llm(NONE)
    assert [ask(client, f"1.1.1.{i}").status_code for i in range(3)] == [200, 200, 429]


def test_limit_lifts_after_the_window_and_forgets_old_keys(monkeypatch):
    now = 1000.0
    monkeypatch.setattr("src.rate_limit.time.monotonic", lambda: now)
    limiter = RateLimiter()
    assert limiter.wait_time({"a": 1}) == 0
    assert limiter.wait_time({"a": 1}) > 0
    now += WINDOW_SECONDS
    assert limiter.wait_time({"b": 1}) == 0
    assert "a" not in limiter._calls
