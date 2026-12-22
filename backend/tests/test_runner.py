"""The worker's run logic, driven by a fake agent instead of Gemini + Playwright."""

from dataclasses import dataclass, field
from typing import Any

from app.models import Run
from worker import runner

SHORTLIST = [
    {
        "id": "j1",
        "title": "Backend Engineer",
        "company": "Acme",
        "location": "Remote",
        "url": "https://jobs.lever.co/acme/1",
        "score": 88,
        "verdict": "strong",
        "reasoning": "Fits.",
        "matched_skills": ["Python"],
        "missing_skills": ["Go"],
    },
    {
        "id": "j2",
        "title": "Platform Engineer",
        "company": "Beta",
        "location": "Pune",
        "url": "https://jobs.ashbyhq.com/beta/2",
        "score": 72,
        "verdict": "possible",
        "reasoning": "Partial.",
    },
]


@dataclass
class Snapshot:
    values: dict
    next: tuple = ()


@dataclass
class FakeAgent:
    start_values: dict = field(default_factory=dict)
    paused: bool = True
    apply_results: list = field(default_factory=list)
    crash: bool = False
    resumed_with: Any = None
    phase: str = "start"

    def stream(self, payload, config):
        assert config == {"configurable": {"thread_id": "r1"}}
        if self.crash:
            raise RuntimeError("Gemini said no")
        if isinstance(payload, dict) and "resume" in payload:
            self.phase = "resume"
            yield {"human_approval_node": {"status": "approved"}}
            yield {"auto_apply_node": {"application_results": self.apply_results}}
            return
        yield {"parse_resume_node": {"resume_data": {}, "status": "resume_parsed"}}
        yield {"search_jobs_node": {"found_jobs": self.start_values.get("found_jobs", [])}}
        yield {"evaluate_jobs_node": {"shortlisted_jobs": self.start_values.get("shortlisted_jobs", [])}}
        if self.paused:
            yield {"__interrupt__": ("interrupt",)}

    def get_state(self, config):
        if self.phase == "resume":
            return Snapshot({**self.start_values, "application_results": self.apply_results})
        return Snapshot(self.start_values, ("human_approval_node",) if self.paused else ())

    def resume_payload(self, approved_job_ids, submit):
        self.resumed_with = (approved_job_ids, submit)
        return {"resume": {"approved_job_ids": approved_job_ids, "submit": submit}}


def add_run(session_factory, **fields) -> None:
    with session_factory() as db:
        db.add(
            Run(
                id="r1",
                resume_name="cv.pdf",
                resume_path="/data/uploads/r1.pdf",
                role="Backend",
                location="Remote",
                **fields,
            )
        )
        db.commit()


def load(session_factory) -> Run:
    with session_factory() as db:
        run = db.get(Run, "r1")
        _ = run.jobs, run.unscored_jobs, run.applications  # load before the session closes
        return run


def paused_agent() -> FakeAgent:
    return FakeAgent(
        start_values={
            "found_jobs": [{}] * 14,
            "shortlisted_jobs": SHORTLIST,
            "status": "awaiting_approval",
        }
    )


def test_start_run_pauses_for_approval_and_saves_shortlist(session_factory):
    add_run(session_factory)
    assert runner.start_run("r1", paused_agent(), session_factory) == "awaiting_approval"
    run = load(session_factory)
    assert run.found_count == 14
    assert [(j.job_key, j.board, j.score) for j in run.jobs] == [("j1", "Lever", 88), ("j2", "Ashby", 72)]
    assert run.jobs[0].missing_skills == ["Go"]
    assert run.jobs[1].matched_skills == []


def test_start_run_with_no_matches(session_factory):
    add_run(session_factory)
    agent = FakeAgent(
        start_values={"found_jobs": [], "status": "no_jobs_found", "errors": ["Search returned nothing."]},
        paused=False,
    )
    assert runner.start_run("r1", agent, session_factory) == "no_matches"
    assert load(session_factory).error == "Search returned nothing."


def test_start_run_reports_agent_errors_as_failed(session_factory):
    add_run(session_factory)
    agent = FakeAgent(start_values={"status": "resume_missing", "errors": ["Resume not found"]}, paused=False)
    assert runner.start_run("r1", agent, session_factory) == "failed"
    assert load(session_factory).error == "Resume not found"


def test_start_run_survives_a_crash(session_factory):
    add_run(session_factory)
    assert runner.start_run("r1", FakeAgent(crash=True), session_factory) == "failed"
    assert "Gemini said no" in load(session_factory).error


def test_start_run_is_skipped_once_past_scoring(session_factory):
    add_run(session_factory, status="awaiting_approval")
    agent = paused_agent()
    assert runner.start_run("r1", agent, session_factory) == "awaiting_approval"
    assert load(session_factory).jobs == []  # untouched


def test_start_run_missing_run(session_factory):
    assert runner.start_run("r1", paused_agent(), session_factory) is None


def test_resume_run_records_applications(session_factory):
    add_run(session_factory)
    agent = paused_agent()
    runner.start_run("r1", agent, session_factory)
    with session_factory() as db:
        run = db.get(Run, "r1")
        run.status, run.approved_job_ids, run.mode = "applying", ["j1", "j2"], "fill_and_submit"
        db.commit()

    agent.apply_results = [
        {
            "job_id": "j1",
            "url": "https://jobs.lever.co/acme/1",
            "status": "submitted",
            "screenshot": "/data/artifacts/lever-1.png",
        },
        {"job_id": "j2", "status": "something_new", "unfilled_required": ["Notice period"], "error": "?"},
    ]
    assert runner.resume_run("r1", agent, session_factory) == "done"
    assert agent.resumed_with == (["j1", "j2"], True)

    apps = {a.job_key: a for a in load(session_factory).applications}
    assert apps["j1"].status == "submitted"
    assert apps["j1"].screenshot_path == "/data/artifacts/lever-1.png"
    assert apps["j1"].title == "Backend Engineer" and apps["j1"].score == 88
    assert apps["j2"].status == "error"  # unknown statuses are not passed through
    assert apps["j2"].board == "Ashby" and apps["j2"].unfilled_required == ["Notice period"]

    # A redelivered task replaces rows instead of doubling them.
    with session_factory() as db:
        db.get(Run, "r1").status = "applying"
        db.commit()
    runner.resume_run("r1", agent, session_factory)
    assert len(load(session_factory).applications) == 2


def test_resume_run_declined(session_factory):
    add_run(session_factory, status="declined", approved_job_ids=[])
    agent = paused_agent()
    assert runner.resume_run("r1", agent, session_factory) == "declined"
    assert agent.resumed_with == ([], False)
    assert load(session_factory).applications == []


def test_resume_run_ignores_runs_not_waiting_to_apply(session_factory):
    add_run(session_factory, status="awaiting_approval")
    agent = paused_agent()
    assert runner.resume_run("r1", agent, session_factory) == "awaiting_approval"
    assert agent.resumed_with is None


def test_resume_run_survives_a_crash(session_factory):
    add_run(session_factory, status="applying", approved_job_ids=["j1"])
    assert runner.resume_run("r1", FakeAgent(crash=True), session_factory) == "failed"


def test_redelivered_start_replaces_the_shortlist(session_factory):
    add_run(session_factory)
    runner.start_run("r1", paused_agent(), session_factory)
    with session_factory() as db:
        db.get(Run, "r1").status = "scoring"  # as if the worker died before finishing
        db.commit()
    assert runner.start_run("r1", paused_agent(), session_factory) == "awaiting_approval"
    assert [j.job_key for j in load(session_factory).jobs] == ["j1", "j2"]


MISSED = {"id": "m1", "title": "SRE", "company": "Gamma", "url": "https://jobs.lever.co/gamma/3"}


def test_unscored_jobs_are_saved_next_to_the_shortlist(session_factory):
    add_run(session_factory)
    agent = paused_agent()
    agent.start_values["unscored_jobs"] = [MISSED, MISSED]  # search can repeat a posting
    assert runner.start_run("r1", agent, session_factory) == "awaiting_approval"
    run = load(session_factory)
    assert [(j.job_key, j.title, j.board) for j in run.unscored_jobs] == [("m1", "SRE", "Lever")]
    assert "m1" not in [j.job_key for j in run.jobs]


def test_no_matches_still_shows_what_was_missed(session_factory):
    add_run(session_factory)
    values = {"found_jobs": [{}] * 2, "unscored_jobs": [MISSED], "status": "no_matches"}
    agent = FakeAgent(start_values=values, paused=False)
    assert runner.start_run("r1", agent, session_factory) == "no_matches"
    assert len(load(session_factory).unscored_jobs) == 1
