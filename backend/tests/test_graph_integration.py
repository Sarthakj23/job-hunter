"""Run the real LangGraph graph (real interrupt + checkpointer + human_approval_node)
through the worker runner, with Gemini, search and Playwright stubbed out.

Needs requirements/worker.txt; skipped when only the API deps are installed."""

import pytest

pytest.importorskip("langgraph")

from langgraph.checkpoint.memory import MemorySaver  # noqa: E402

from agent import graph as g  # noqa: E402
from app.models import Run  # noqa: E402
from worker import runner  # noqa: E402
from worker.agent_adapter import LangGraphAgent  # noqa: E402

JOBS = [
    {
        "id": "g1",
        "title": "Backend Engineer",
        "company": "Acme",
        "url": "https://jobs.lever.co/acme/1",
        "score": 90,
    },
    {
        "id": "g2",
        "title": "Data Engineer",
        "company": "Beta",
        "url": "https://jobs.ashbyhq.com/b/2",
        "score": 80,
    },
]


class FakeApplyTool:
    calls: list[dict] = []

    @classmethod
    def invoke(cls, args: dict) -> dict:
        cls.calls.append(args)
        return {
            "status": "submitted" if args["submit"] else "filled_not_submitted",
            "screenshot": "/tmp/x.png",
        }


@pytest.fixture
def stubbed_graph(monkeypatch):
    monkeypatch.setattr(
        g, "parse_resume_node", lambda s: {"resume_data": {"first_name": "Ada"}, "status": "ok"}
    )
    monkeypatch.setattr(
        g, "search_jobs_node", lambda s: {"found_jobs": JOBS + [{"id": "x"}], "status": "jobs_found"}
    )
    monkeypatch.setattr(
        g, "evaluate_jobs_node", lambda s: {"shortlisted_jobs": JOBS, "status": "awaiting_approval"}
    )
    monkeypatch.setattr(g, "apply_to_job", FakeApplyTool)
    monkeypatch.setattr(g.time, "sleep", lambda _: None)
    FakeApplyTool.calls = []
    return LangGraphAgent(g.build_graph(checkpointer=MemorySaver()))


@pytest.mark.parametrize("mode", ["fill_and_stop", "fill_and_submit"])
def test_pause_approve_resume_end_to_end(stubbed_graph, session_factory, mode):
    with session_factory() as db:
        db.add(Run(id="r1", resume_name="cv.pdf", resume_path="/tmp/cv.pdf"))
        db.commit()

    assert runner.start_run("r1", stubbed_graph, session_factory) == "awaiting_approval"
    assert FakeApplyTool.calls == []  # nothing is applied before the human says so

    with session_factory() as db:
        run = db.get(Run, "r1")
        assert run.found_count == 3
        assert [j.job_key for j in run.jobs] == ["g1", "g2"]
        run.status, run.approved_job_ids, run.mode = "applying", ["g2"], mode
        db.commit()

    assert runner.resume_run("r1", stubbed_graph, session_factory) == "done"
    assert [c["job_url"] for c in FakeApplyTool.calls] == ["https://jobs.ashbyhq.com/b/2"]
    assert FakeApplyTool.calls[0]["submit"] is (mode == "fill_and_submit")

    with session_factory() as db:
        apps = db.get(Run, "r1").applications
        assert [(a.job_key, a.status) for a in apps] == [
            ("g2", "submitted" if mode == "fill_and_submit" else "filled_not_submitted")
        ]


def test_search_falls_back_to_duckduckgo_without_a_tavily_key(monkeypatch):
    """Building the tool imports its client package, so this catches a missing `ddgs`."""
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    provider, _ = g.get_search_tool()
    assert provider == "duckduckgo"


class FakeGemini:
    """Stands in for get_llm(): scores by job title, or fails when it says so."""

    def __init__(self, scores: dict[str, int]) -> None:
        self.scores = scores

    def with_structured_output(self, _schema):
        return self

    def invoke(self, messages):
        text = messages[1].content
        for title, score in self.scores.items():
            if f"title: {title}\n" in text:
                return g.JobEvaluation(score=score, verdict="strong", reasoning="Fits.")
        raise RuntimeError("503 UNAVAILABLE")


@pytest.fixture
def score_with(monkeypatch):
    def _score(scores: dict[str, int]) -> dict:
        seen = []

        def fake_get_llm(**kwargs):
            seen.append(kwargs)
            return FakeGemini(scores)

        monkeypatch.setattr(g, "get_llm", fake_get_llm)
        monkeypatch.setattr(g, "_limiter", lambda _: g.RateLimiter(1_000_000, sleep=lambda _: None))
        jobs = [{"id": str(i), "title": t, "url": f"https://x/{i}"} for i, t in enumerate("ABC")]
        out = g.evaluate_jobs_node({"found_jobs": jobs, "resume_data": {}, "score_threshold": 70})
        assert all(k["max_retries"] == 1 for k in seen)  # SDK retries would dodge the rate limiter
        return out

    return _score


def test_unscored_jobs_are_reported_not_given_a_zero(score_with):
    out = score_with({"A": 150, "C": 40})
    assert [(j["title"], j["score"]) for j in out["scored_jobs"]] == [("A", 100), ("C", 40)]
    assert [j["title"] for j in out["shortlisted_jobs"]] == ["A"]
    assert [j["title"] for j in out["unscored_jobs"]] == ["B"]
    assert out["status"] == "awaiting_approval"


def test_run_fails_with_a_reason_when_nothing_could_be_scored(score_with):
    out = score_with({})
    assert out["status"] == "evaluation_failed"
    assert "could not score any" in out["errors"][0]
    assert len(out["unscored_jobs"]) == 3


def test_every_gemini_call_has_a_time_limit(monkeypatch):
    pytest.importorskip("langchain_google_genai")
    monkeypatch.setenv("GOOGLE_API_KEY", "test")
    assert g.get_llm().timeout == g.REQUEST_TIMEOUT > 0


class FakeSearch:
    def invoke(self, _query):
        return [
            {
                "title": "page_title",
                "url": "https://job-boards.greenhouse.io/capco/jobs/8",
                "content": "# Analyst",
            },
            {
                "title": "Jobs at Sigmoid",
                "url": "https://job-boards.greenhouse.io/sigmoid/jobs/9",
                "content": "",
            },
        ]


class FakeExtractor(FakeGemini):
    def __init__(self, answer=None) -> None:
        self.answer = answer

    def invoke(self, _messages):
        if self.answer is None:
            raise RuntimeError("503 UNAVAILABLE")
        return self.answer


@pytest.mark.parametrize("gemini_up", [True, False])
def test_jobs_have_a_company_whether_or_not_gemini_tidies_them(monkeypatch, gemini_up):
    url = "https://job-boards.greenhouse.io/capco/jobs/8"
    answer = g.ExtractedJobs(jobs=[g.JobPosting(title="Analyst", url=url)]) if gemini_up else None
    monkeypatch.setattr(g, "get_search_tool", lambda: ("duckduckgo", FakeSearch()))
    monkeypatch.setattr(g, "get_llm", lambda **_: FakeExtractor(answer))
    out = g.search_jobs_node({"resume_data": {}, "search_preferences": {"keywords": "analyst"}})
    assert [(j["title"], j["company"]) for j in out["found_jobs"]] == [("Analyst", "Capco")]
