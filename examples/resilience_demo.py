"""Break things on purpose. No LLM needed. Run: uv run -m examples.resilience_demo"""
import asyncio
import random
import time
from itertools import pairwise

from app.resilience import CircuitBreaker, with_retry
from app.rollout import in_canary


class Busy(Exception):
    """Stands for HTTP 429 or 503."""


print("=== 1. Retry with backoff")
attempts = []


def busy_twice() -> str:
    attempts.append(time.perf_counter())
    if len(attempts) < 3:
        raise Busy
    return "answer"


print("  result:", with_retry(busy_twice, (Busy,)), "after", len(attempts), "attempts, waits:",
      [f"{b - a:.2f}s" for a, b in pairwise(attempts)])

print("\n=== 2. Circuit breaker")
breaker, calls = CircuitBreaker(max_failures=3, pause=0.5), 0
for _ in range(10):
    if breaker.is_open:
        continue  # fail fast, or use the fallback model
    calls += 1
    breaker.record(ok=False)
print(f"  10 requests while the provider is down, only {calls} reached it")
time.sleep(0.5)
print("  after the pause we try again:", not breaker.is_open)

print("\n=== 3. 1,000 calls with a concurrency limit")


async def fake_llm(item: int) -> int:
    await asyncio.sleep(0.02)           # waiting for the network
    if random.random() < 0.2:
        raise Busy                      # 20% of the calls fail
    return item * 2


async def call_with_retry(item: int, retries: int = 6) -> int:
    for attempt in range(retries + 1):
        try:
            return await asyncio.wait_for(fake_llm(item), timeout=5)
        except (TimeoutError, Busy):
            if attempt == retries:
                raise
            await asyncio.sleep(random.uniform(0, 0.05 * 2 ** attempt))
    raise AssertionError("unreachable")


async def run_all(items: range, limit: int) -> list:
    semaphore = asyncio.Semaphore(limit)

    async def one(item: int) -> int:
        async with semaphore:
            return await call_with_retry(item)

    return await asyncio.gather(*(one(i) for i in items), return_exceptions=True)  # one failure does not stop the rest


for limit in (10, 100):
    start = time.perf_counter()
    results = asyncio.run(run_all(range(1000), limit))
    failed = sum(isinstance(r, Exception) for r in results)
    print(f"  limit {limit:3}: {time.perf_counter() - start:.1f}s, {failed} failed  (one by one: at least 20s)")

print("\n=== 4. Canary: 10% of 1,000 users, always the same ones")
users = [f"user{i}" for i in range(1000)]
print("  in canary:", sum(in_canary(u, 10, "answer_v3") for u in users),
      " stable:", all(in_canary(u, 10, "answer_v3") == in_canary(u, 10, "answer_v3") for u in users))
