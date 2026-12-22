"""Client-side rate limiting for provider calls."""

import threading
import time


class RateLimiter:
    """Spreads work evenly over time; shared by all threads.

    Several documents can be indexed at once, each in its own thread,
    but the provider counts them together.
    """

    def __init__(self, per_minute: int) -> None:
        """Allow ``per_minute`` items per minute on average."""
        self._seconds_per_item = 60 / per_minute
        self._lock = threading.Lock()
        self._next_free = 0.0

    def wait(self, items: int) -> None:
        """Block until ``items`` more items may be sent."""
        # Reserve a slot under the lock, sleep outside it.
        with self._lock:
            now = time.monotonic()
            start = max(now, self._next_free)
            self._next_free = start + items * self._seconds_per_item
        time.sleep(start - now)
