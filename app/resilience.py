"""What to do when the model provider is slow, busy or down."""
import random
import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


def with_retry(call: Callable[[], T], retry_on: tuple[type[Exception], ...], retries: int = 3,
               base: float = 0.5) -> T:
    """Exponential backoff with jitter: wait 0-0.5s, then 0-1s, then 0-2s. Only for errors that can go away."""
    for attempt in range(retries + 1):
        try:
            return call()
        except retry_on:
            if attempt == retries:
                raise
            time.sleep(random.uniform(0, base * 2 ** attempt))
    raise AssertionError("unreachable")


class CircuitBreaker:
    """After too many failures in a row, stop calling for a while. This gives the provider time to recover."""

    def __init__(self, max_failures: int = 3, pause: float = 30.0):
        self.max_failures, self.pause = max_failures, pause
        self.failures, self.open_until = 0, 0.0

    @property
    def is_open(self) -> bool:
        return time.monotonic() < self.open_until

    def record(self, ok: bool) -> None:
        self.failures = 0 if ok else self.failures + 1
        if self.failures >= self.max_failures:
            self.open_until, self.failures = time.monotonic() + self.pause, 0
