"""Drive the LangGraph agent for one run and mirror its progress into Postgres.

No LangGraph imports here: the agent is passed in, so tests can use a fake one.
The real adapter lives in worker/agent_adapter.py.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator
from typing import Any, Protocol

from sqlalchemy.orm import Session

from app.boards import detect_board
from app.models import Application, Job, Run, UnscoredJob

log = logging.getLogger(__name__)

SessionFactory = Callable[[], Session]

# What the UI should say once each node has finished.
STATUS_AFTER_NODE = {"parse_resume_node": "searching", "search_jobs_node": "scoring"}
START_STATES = {"queued", "parsing", "searching", "scoring"}
NO_MATCH_STATES = {"no_jobs_found", "no_matches"}
APPLICATION_STATES = {
    "submitted",
    "submitted_unconfirmed",
    "filled_not_submitted",
    "blocked",
    "manual_required",
    "unsupported",
    "failed",
    "error",
}


class AgentLike(Protocol):
    def stream(self, payload: Any, config: dict) -> Iterator[dict[str, Any]]: ...
    def get_state(self, config: dict) -> Any: ...  # needs .values and .next
    def resume_payload(self, approved_job_ids: list[str], submit: bool) -> Any: ...


def thread_config(run_id: str) -> dict:
    return {"configurable": {"thread_id": run_id}}


def _set(session_factory: SessionFactory, run_id: str, **fields: Any) -> None:
    with session_factory() as db:
        run = db.get(Run, run_id)
        if run is None:
            return
        for k, v in fields.items():
            setattr(run, k, v)
        db.commit()


def start_run(run_id: str, agent: AgentLike, session_factory: SessionFactory) -> str | None:
    """parse -> search -> score, then stop at the approval interrupt."""
    with session_factory() as db:
        run = db.get(Run, run_id)
        if run is None:
            log.warning("start_run: run %s does not exist", run_id)
            return None
        if run.status not in START_STATES:
            log.info("start_run: run %s is already %s, skipping", run_id, run.status)
            return run.status
        run.status, run.error = "parsing", None
        db.commit()
        initial = {
            "resume_path": run.resume_path,
            "search_preferences": {"keywords": run.role, "location": run.location},
            "score_threshold": run.score_threshold,
            "max_shortlist": 10,
            "submit_applications": False,  # chosen later, at approval time
            "headless": True,
        }

    config = thread_config(run_id)
    try:
        for chunk in agent.stream(initial, config):
            for node, update in chunk.items():
                if not isinstance(update, dict):
                    continue  # e.g. the "__interrupt__" marker
                fields: dict[str, Any] = {}
                if node in STATUS_AFTER_NODE:
                    fields["status"] = STATUS_AFTER_NODE[node]
                if node == "search_jobs_node":
                    fields["found_count"] = len(update.get("found_jobs") or [])
                if fields:
                    _set(session_factory, run_id, **fields)
        snapshot = agent.get_state(config)
    except Exception as exc:  # noqa: BLE001
        log.exception("start_run: agent crashed for %s", run_id)
        _set(session_factory, run_id, status="failed", error=f"The agent crashed: {exc}")
        return "failed"

    values = snapshot.values or {}
    errors = "; ".join(values.get("errors") or []) or None
    with session_factory() as db:
        run = db.get(Run, run_id)
        assert run is not None
        if values.get("found_jobs") is not None:
            run.found_count = len(values["found_jobs"])
        run.jobs.clear()
        run.unscored_jobs.clear()
        db.flush()  # delete before insert, or a redelivery trips the (run_id, job_key) unique keys
        # Keyed by id: the search clean-up can return the same posting twice.
        for key, j in {j["id"]: j for j in values.get("unscored_jobs") or []}.items():
            url = j.get("url", "")
            run.unscored_jobs.append(
                UnscoredJob(
                    job_key=key,
                    title=(j.get("title") or "")[:300],
                    company=(j.get("company") or "")[:200],
                    url=url,
                    board=detect_board(url),
                )
            )
        if snapshot.next:  # paused inside human_approval_node
            for j in values.get("shortlisted_jobs") or []:
                url = j.get("url", "")
                run.jobs.append(
                    Job(
                        job_key=j["id"],
                        title=(j.get("title") or "")[:300],
                        company=(j.get("company") or "")[:200],
                        location=(j.get("location") or "")[:200],
                        url=url,
                        board=detect_board(url),
                        score=int(j.get("score") or 0),
                        verdict=j.get("verdict") or "weak",
                        reasoning=j.get("reasoning") or "",
                        matched_skills=list(j.get("matched_skills") or []),
                        missing_skills=list(j.get("missing_skills") or []),
                    )
                )
            run.status = "awaiting_approval"
        elif values.get("status") in NO_MATCH_STATES:
            run.status, run.error = "no_matches", errors
        else:
            run.status = "failed"
            run.error = errors or f"The agent stopped early ({values.get('status') or 'unknown'})."
        db.commit()
        return run.status


def resume_run(run_id: str, agent: AgentLike, session_factory: SessionFactory) -> str | None:
    """Feed the human's choice back into the paused graph and record what got applied."""
    with session_factory() as db:
        run = db.get(Run, run_id)
        if run is None:
            log.warning("resume_run: run %s does not exist", run_id)
            return None
        if run.status not in ("applying", "declined"):
            log.info("resume_run: run %s is %s, nothing to resume", run_id, run.status)
            return run.status
        approved = list(run.approved_job_ids or [])
        submit = run.mode == "fill_and_submit"
        jobs = {j.job_key: (j.title, j.company, j.url, j.score) for j in run.jobs}

    config = thread_config(run_id)
    try:
        for _ in agent.stream(agent.resume_payload(approved, submit), config):
            pass
        snapshot = agent.get_state(config)
    except Exception as exc:  # noqa: BLE001
        log.exception("resume_run: agent crashed for %s", run_id)
        _set(session_factory, run_id, status="failed", error=f"The agent crashed while applying: {exc}")
        return "failed"

    results = (snapshot.values or {}).get("application_results") or []
    with session_factory() as db:
        run = db.get(Run, run_id)
        assert run is not None
        run.applications.clear()  # a redelivered task must not double the rows
        db.flush()
        for r in results:
            key = r.get("job_id", "")
            title, company, url, score = jobs.get(key, ("", "", "", 0))
            url = r.get("url") or url
            status = r.get("status") if r.get("status") in APPLICATION_STATES else "error"
            run.applications.append(
                Application(
                    job_key=key,
                    title=(r.get("title") or title)[:300],
                    company=(r.get("company") or company)[:200],
                    board=detect_board(url),
                    url=url,
                    score=score,
                    status=status,
                    screenshot_path=r.get("screenshot"),
                    unfilled_required=list(r.get("unfilled_required") or []),
                    error=r.get("error"),
                )
            )
        run.status = "done" if approved else "declined"
        db.commit()
        return run.status
