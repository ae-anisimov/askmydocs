"""Tests for the rate limiter, with a fake clock."""

import pytest

from app.providers import rate_limit
from app.providers.rate_limit import RateLimiter


class FakeTime:
    """Stands in for the ``time`` module: sleeping moves the clock."""

    def __init__(self) -> None:
        self.now = 100.0
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def test_batches_are_spread_over_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    clock = FakeTime()
    monkeypatch.setattr(rate_limit, "time", clock)
    limiter = RateLimiter(per_minute=80)

    for _ in range(3):
        limiter.wait(20)
    clock.now += 60
    limiter.wait(20)

    # The first batch and a batch after a pause go at once.
    assert clock.sleeps == [0, 15, 15, 0]
