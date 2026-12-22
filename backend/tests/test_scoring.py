"""The scoring engine on a fake clock: nothing here really waits or calls Gemini."""

import pytest

from agent.scoring import ERROR_PAUSE, RATE_LIMIT_PAUSE, RateLimiter, ScoringModel, score_all


class Clock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class FakeModel:
    """Takes `takes` seconds per call; `behave(prompt)` returns a result or raises."""

    def __init__(self, clock, behave, takes=0.0, per_minute=12) -> None:
        self.clock, self.behave, self.takes = clock, behave, takes
        self.calls: list[tuple[float, object]] = []
        limiter = RateLimiter(per_minute, clock=clock, sleep=clock.sleep)
        self.model = ScoringModel("fake", self, limiter)

    def __call__(self, prompt):
        self.calls.append((self.clock.now, prompt))
        self.clock.now += self.takes
        return self.behave(prompt)


def down(_):
    raise RuntimeError("503 UNAVAILABLE")


def quota(_):
    raise RuntimeError("Error calling model (RESOURCE_EXHAUSTED): 429")


def run(clock, primary, fallback, prompts, budget=300):
    return score_all(prompts, primary.model, fallback.model, workers=1, budget_seconds=budget, clock=clock)


@pytest.fixture
def clock():
    return Clock()


def test_requests_stay_within_the_per_minute_limit(clock):
    primary, fallback = FakeModel(clock, str), FakeModel(clock, down)
    assert run(clock, primary, fallback, range(28)) == [str(i) for i in range(28)]
    times = [t for t, _ in primary.calls]
    assert all(b - a >= 5 for a, b in zip(times, times[1:], strict=False))  # 12 a minute
    assert fallback.calls == []


def test_overloaded_primary_is_dropped_after_two_strikes(clock):
    primary, fallback = FakeModel(clock, down), FakeModel(clock, str)
    assert run(clock, primary, fallback, range(10)) == [str(i) for i in range(10)]
    assert len(primary.calls) == 2
    assert len(fallback.calls) == 10


def test_one_off_failures_do_not_drop_the_primary(clock):
    primary = FakeModel(clock, lambda p: down(p) if p in (1, 3, 5) else "good")
    fallback = FakeModel(clock, lambda _: "rough")
    assert run(clock, primary, fallback, range(7)) == [
        "good", "rough", "good", "rough", "good", "rough", "good",
    ]  # fmt: skip


def test_a_hung_gemini_cannot_outlast_the_budget(clock):
    """The bug this replaced: 7 of 28 jobs scored after eight minutes, and no end in sight."""
    primary, fallback = FakeModel(clock, down, takes=45), FakeModel(clock, down, takes=45)
    assert run(clock, primary, fallback, range(28), budget=300) == [None] * 28
    assert clock.now <= 300 + 45  # at most one call past the budget


def test_scores_made_before_the_budget_ran_out_are_kept(clock):
    primary, fallback = FakeModel(clock, str, takes=30), FakeModel(clock, down)
    results = run(clock, primary, fallback, range(20), budget=100)
    assert results == ["0", "1", "2", "3"] + [None] * 16


@pytest.mark.parametrize(("failure", "pause"), [(quota, RATE_LIMIT_PAUSE), (down, ERROR_PAUSE)])
def test_waits_longer_after_a_rate_limit_than_after_an_outage(clock, failure, pause):
    answers = iter([failure, str])
    primary = FakeModel(clock, down)
    fallback = FakeModel(clock, lambda p: next(answers)(p), per_minute=6000)
    assert run(clock, primary, fallback, ["x"]) == ["x"]
    first, second = (t for t, _ in fallback.calls)
    assert second - first == pytest.approx(pause)


def test_an_empty_answer_is_retried_not_scored(clock):
    primary, fallback = FakeModel(clock, lambda _: None), FakeModel(clock, str)
    assert run(clock, primary, fallback, ["x"]) == ["x"]


def test_results_keep_their_order_across_threads():
    fast = RateLimiter(per_minute=1_000_000)
    model = ScoringModel("fake", str, fast)
    results = score_all(range(50), model, model, workers=8, budget_seconds=30)
    assert results == [str(i) for i in range(50)]
