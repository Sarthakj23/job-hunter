"""Score many postings against a slow, rate-limited model without ever hanging.

No Gemini imports here: the models are passed in, so tests can use fakes.

Three things keep a run bounded:
  - every request waits for a slot from a per-model RateLimiter, retries included;
  - a model that keeps failing is dropped in favour of the fallback;
  - no new request starts once the time budget is spent.
A posting that never gets a score comes back as None, so the caller can say so
instead of passing it off as a bad match.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

logger = logging.getLogger(__name__)

ATTEMPTS = 4  # per posting; only the first uses the primary model
PRIMARY_STRIKES = 2  # failures in a row before the rest of the run skips the primary
RATE_LIMIT_PAUSE = 20.0  # seconds to stay quiet after a 429
ERROR_PAUSE = 3.0  # seconds to stay quiet after anything else, e.g. a 503


class RateLimiter:
    """Hands out evenly spaced request slots. Safe to share between threads."""

    def __init__(
        self,
        per_minute: float,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._interval = 60.0 / per_minute
        self._clock, self._sleep = clock, sleep
        self._next = 0.0
        self._lock = threading.Lock()

    def acquire(self, deadline: float) -> bool:
        """Wait for the next slot. False, without waiting, if it falls after the deadline."""
        with self._lock:
            now = self._clock()
            slot = max(now, self._next)
            if slot >= deadline:
                return False
            self._next = slot + self._interval
        if slot > now:
            self._sleep(slot - now)
        return True

    def back_off(self, seconds: float) -> None:
        with self._lock:
            self._next = max(self._next, self._clock() + seconds)


@dataclass(frozen=True)
class ScoringModel:
    name: str
    invoke: Callable[[Any], Any]
    limiter: RateLimiter


def is_rate_limit(exc: BaseException) -> bool:
    code = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    return code == 429 or "RESOURCE_EXHAUSTED" in str(exc)


def score_all(
    prompts: Sequence[Any],
    primary: ScoringModel,
    fallback: ScoringModel,
    *,
    workers: int,
    budget_seconds: float,
    clock: Callable[[], float] = time.monotonic,
) -> list[Any | None]:
    """One result per prompt, in order. None means it could not be scored in time."""
    deadline = clock() + budget_seconds
    lock = threading.Lock()
    strikes = 0

    def score_one(prompt: Any) -> Any | None:
        nonlocal strikes
        for attempt in range(ATTEMPTS):
            use_primary = attempt == 0 and strikes < PRIMARY_STRIKES
            model = primary if use_primary else fallback
            if not model.limiter.acquire(deadline):
                return None
            try:
                result = model.invoke(prompt)
                if result is None:
                    raise ValueError("the model returned no structured answer")
            except Exception as exc:  # noqa: BLE001
                logger.warning("%s failed (attempt %d): %s", model.name, attempt + 1, str(exc)[:200])
                model.limiter.back_off(RATE_LIMIT_PAUSE if is_rate_limit(exc) else ERROR_PAUSE)
                if use_primary:
                    with lock:
                        strikes += 1
                        if strikes == PRIMARY_STRIKES:
                            logger.warning("Scoring the rest with %s", fallback.name)
                continue
            if use_primary:
                with lock:
                    # Once dropped, stay dropped: a late success must not flip it back.
                    if strikes < PRIMARY_STRIKES:
                        strikes = 0
            return result
        return None

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        return list(pool.map(score_one, prompts))
