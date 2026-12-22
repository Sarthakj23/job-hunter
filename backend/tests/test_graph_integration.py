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
