"""Limits how often each client, and everyone together, can call the endpoints that cost money.

Counts are kept in this process's memory. With several Cloud Run instances each one counts
separately, so the real limit is up to (limit x instances). A shared store would fix that.
"""

import time
from collections import defaultdict, deque
from threading import Lock

from fastapi import HTTPException, Request

from src.config import get_settings

WINDOW_SECONDS = 60


class RateLimiter:
    """Allows at most `limit` calls per key in any 60-second window."""

    def __init__(self) -> None:
        self._calls: dict[str, deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def wait_time(self, limits: dict[str, int]) -> float:
        """Records a call against every key and returns 0, or, if any key is at its limit,
        records nothing and returns the seconds to wait."""
        now = time.monotonic()
        with self._lock:
            for key in list(self._calls):  # forget old calls, so memory doesn't grow forever
                calls = self._calls[key]
                while calls and calls[0] <= now - WINDOW_SECONDS:
                    calls.popleft()
                if not calls:
                    del self._calls[key]
            for key, limit in limits.items():
                if len(self._calls.get(key, ())) >= limit:
                    return self._calls[key][0] + WINDOW_SECONDS - now
            for key in limits:
                self._calls[key].append(now)
            return 0

    def reset(self) -> None:
        self._calls.clear()


limiter = RateLimiter()


def client_ip(request: Request) -> str:
    """Cloud Run appends the real client address to X-Forwarded-For. Anything before the last
    entry was sent by the client and could be faked to dodge the limit."""
    forwarded = request.headers.get("x-forwarded-for", "")
    last = forwarded.split(",")[-1].strip()
    return last or (request.client.host if request.client else "unknown")


def _check(limits: dict[str, int]) -> None:
    wait = limiter.wait_time(limits)
    if wait > 0:
        seconds = int(wait) + 1
        raise HTTPException(
            status_code=429,
            detail=f"Too many requests. Please try again in {seconds} seconds.",
            headers={"Retry-After": str(seconds)},
        )


def limit_questions(request: Request) -> None:
    s = get_settings()
    _check({f"ask:{client_ip(request)}": s.ask_limit_per_client, "ask": s.ask_limit_total})


def limit_admin(request: Request) -> None:
    """Checked before the passcode, so it also slows down guessing."""
    _check({f"admin:{client_ip(request)}": get_settings().admin_limit_per_client})
