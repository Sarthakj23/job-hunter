from pathlib import Path

from app import queue
from app.config import get_settings
from app.db import SessionLocal, engine, init_db
from app.models import Run, UnscoredJob
from tests.conftest import PDF


def upload(client, data=PDF, name="cv.pdf", **form):
    fields = {"role": "Backend engineer", "location": "Remote", "score_threshold": "75", **form}
    return client.post("/api/runs", data=fields, files={"resume": (name, data, "application/pdf")})


def test_create_run_saves_resume_and_enqueues(client, enqueued):
    res = upload(client)
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["status"] == "queued"
    assert body["preferences"] == {"role": "Backend engineer", "location": "Remote", "score_threshold": 75}
    assert body["resume_name"] == "cv.pdf"
    assert body["jobs"] == [] and body["results"] == []
    assert enqueued == [("start", body["id"])]
    assert (get_settings().upload_dir / f"{body['id']}.pdf").read_bytes() == PDF


def test_rejects_non_pdf(client, enqueued):
    res = client.post("/api/runs", files={"resume": ("cv.docx", b"PK..", "application/msword")})
    assert res.status_code == 422
    assert enqueued == []


def test_rejects_file_that_only_claims_to_be_pdf(client):
    assert upload(client, data=b"not really a pdf").status_code == 422


def test_rejects_oversized_upload(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_upload_mb", 0)
    assert upload(client).status_code == 413


def test_rejects_threshold_out_of_range(client):
    assert upload(client, score_threshold="150").status_code == 422


def test_queue_outage_marks_run_failed(client, monkeypatch):
    def broken(_):
        raise ConnectionError("redis down")

    monkeypatch.setattr(queue, "enqueue_start", broken)
    res = upload(client)
    assert res.status_code == 503
    with SessionLocal() as db:
        run = db.query(Run).one()
        assert run.status == "failed"
        assert "queue" in run.error


def test_get_run_404(client):
    assert client.get("/api/runs/nope").status_code == 404


def test_get_run_returns_shortlist_best_first(client, awaiting_run):
    body = client.get(f"/api/runs/{awaiting_run}").json()
    assert body["status"] == "awaiting_approval"
    assert [j["id"] for j in body["jobs"]] == ["aaa", "bbb"]
    assert body["jobs"][0]["board"] == "Greenhouse"


def test_list_runs(client, awaiting_run):
    upload(client)
    ids = [r["id"] for r in client.get("/api/runs").json()]
    assert len(ids) == 2 and awaiting_run in ids


def test_approve_moves_run_to_applying(client, enqueued, awaiting_run):
    res = client.post(
        f"/api/runs/{awaiting_run}/approve", json={"approved_job_ids": ["aaa"], "mode": "fill_and_submit"}
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "applying"
    assert body["approved_job_ids"] == ["aaa"]
    assert body["mode"] == "fill_and_submit"
    assert enqueued == [("resume", awaiting_run)]


def test_approve_nothing_declines_but_still_resumes_graph(client, enqueued, awaiting_run):
    res = client.post(f"/api/runs/{awaiting_run}/approve", json={"approved_job_ids": []})
    assert res.json()["status"] == "declined"
    assert enqueued == [("resume", awaiting_run)]


def test_approve_rejects_unknown_job_ids(client, enqueued, awaiting_run):
    res = client.post(f"/api/runs/{awaiting_run}/approve", json={"approved_job_ids": ["zzz"]})
    assert res.status_code == 422
    assert enqueued == []


def test_approve_twice_is_a_conflict(client, awaiting_run):
    client.post(f"/api/runs/{awaiting_run}/approve", json={"approved_job_ids": ["aaa"]})
    res = client.post(f"/api/runs/{awaiting_run}/approve", json={"approved_job_ids": ["bbb"]})
    assert res.status_code == 409


def test_approve_queue_outage_keeps_run_waiting(client, monkeypatch, awaiting_run):
    def broken(_):
        raise ConnectionError("redis down")

    monkeypatch.setattr(queue, "enqueue_resume", broken)
    res = client.post(f"/api/runs/{awaiting_run}/approve", json={"approved_job_ids": ["aaa"]})
    assert res.status_code == 503
    assert client.get(f"/api/runs/{awaiting_run}").json()["status"] == "awaiting_approval"


def test_resume_file_lands_in_upload_dir(client):
    run_id = upload(client).json()["id"]
    with SessionLocal() as db:
        assert Path(db.get(Run, run_id).resume_path).exists()


def test_get_run_lists_unscored_jobs(client, awaiting_run, session_factory):
    assert client.get(f"/api/runs/{awaiting_run}").json()["unscored_jobs"] == []
    with session_factory() as db:
        missed = UnscoredJob(run_id=awaiting_run, job_key="m1", title="SRE", url="https://x/1")
        db.add(missed)
        db.commit()
    body = client.get(f"/api/runs/{awaiting_run}").json()
    assert body["unscored_jobs"] == [
        {"id": "m1", "title": "SRE", "company": "", "url": "https://x/1", "board": "Other"}
    ]
    # Never scored, so never approvable.
    r = client.post(f"/api/runs/{awaiting_run}/approve", json={"approved_job_ids": ["m1"]})
    assert r.status_code >= 400


def test_startup_upgrades_a_database_from_before_unscored_jobs(client, awaiting_run):
    UnscoredJob.__table__.drop(engine)
    init_db()
    assert client.get(f"/api/runs/{awaiting_run}").json()["unscored_jobs"] == []
