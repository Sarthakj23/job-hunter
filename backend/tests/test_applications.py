from app.db import SessionLocal
from app.models import Application


def test_lists_applications_with_screenshot_urls(client, awaiting_run):
    with SessionLocal() as db:
        db.add_all(
            [
                Application(
                    run_id=awaiting_run,
                    job_key="aaa",
                    title="Engineer aaa",
                    company="Acme",
                    board="Greenhouse",
                    url="https://boards.greenhouse.io/acme/jobs/aaa",
                    score=91,
                    status="filled_not_submitted",
                    screenshot_path="/data/artifacts/greenhouse-1700000000.png",
                    unfilled_required=["Notice period"],
                ),
                Application(
                    run_id=awaiting_run,
                    job_key="bbb",
                    title="Engineer bbb",
                    company="Acme",
                    board="Workday",
                    url="https://acme.myworkdayjobs.com/x",
                    score=75,
                    status="unsupported",
                ),
            ]
        )
        db.commit()

    body = client.get("/api/applications").json()
    assert len(body) == 2
    by_job = {a["job_id"]: a for a in body}
    assert by_job["aaa"]["screenshot_url"] == "/api/artifacts/greenhouse-1700000000.png"
    assert by_job["aaa"]["unfilled_required"] == ["Notice period"]
    assert by_job["bbb"]["screenshot_url"] is None

    run = client.get(f"/api/runs/{awaiting_run}").json()
    assert {r["job_id"] for r in run["results"]} == {"aaa", "bbb"}


def test_empty_list(client):
    assert client.get("/api/applications").json() == []
