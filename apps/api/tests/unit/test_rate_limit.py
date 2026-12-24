"""Pembatas percobaan dengan jam terkendali."""

from __future__ import annotations

from app.services import rate_limit
from app.services.rate_limit import AttemptLimiter


class Clock:
    now = 0.0

    def __call__(self) -> float:
        return self.now


def test_blocks_after_limit_until_the_oldest_attempt_leaves_the_window():
    clock = Clock()
    limiter = AttemptLimiter(2, 60, clock)
    assert limiter.attempt("a") == 0
    clock.now = 10
    assert limiter.attempt("a") == 0
    clock.now = 20
    assert limiter.attempt("a") == 40
    assert limiter.attempt("b") == 0  # nama lain tidak ikut terblokir
    clock.now = 59.5
    assert limiter.attempt("a") == 1
    clock.now = 60  # percobaan yang ditolak tidak memperpanjang tunggu
    assert limiter.attempt("a") == 0
    assert limiter.attempt("a") == 10


def test_reset_clears_the_count():
    limiter = AttemptLimiter(1, 60, Clock())
    assert limiter.attempt("a") == 0
    limiter.reset("a")
    assert limiter.attempt("a") == 0


def test_memory_is_bounded(monkeypatch):
    monkeypatch.setattr(rate_limit, "MAX_KEYS", 3)
    limiter = AttemptLimiter(1, 60, Clock())
    for key in "abcd":
        limiter.attempt(key)
    assert list(limiter._attempts) == ["b", "c", "d"]
