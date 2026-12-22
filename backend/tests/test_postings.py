"""Titles and URLs here are real ones from Tavily, so the rules match what boards serve."""

import pytest

from agent.postings import company_from_url, posting_from_result

GH, LEVER = "https://job-boards.greenhouse.io", "https://jobs.lever.co"
ASHBY, WORKABLE = "https://jobs.ashbyhq.com", "https://apply.workable.com"


@pytest.mark.parametrize(
    ("title", "url", "role", "company"),
    [
        (
            "Job Application for Senior Back-End Engineer (Python) at Remote People",
            f"{GH}/remotepeople/jobs/5073177101",
            "Senior Back-End Engineer (Python)",
            "Remote People",
        ),
        (
            "Job Application for Lead Product Designer, London, UK at Careers at Eucalyptus",
            f"{GH}/eucalyptus/jobs/4725986005",
            "Lead Product Designer, London, UK",
            "Eucalyptus",
        ),
        (
            "Staff Data Analyst, Bengaluru | Coupang Careers",
            f"{GH}/coupang/jobs/8143295",
            "Staff Data Analyst, Bengaluru",
            "Coupang",
        ),
        (
            "Jobgether - Senior Software Engineer - Backend/Python",
            f"{LEVER}/jobgether/50cd8a77",
            "Senior Software Engineer - Backend/Python",
            "Jobgether",
        ),
        (
            "Weekday - Data Management Analyst",
            f"{LEVER}/weekdayworks/b51cc44e",
            "Data Management Analyst",
            "Weekday",
        ),
        (
            "Senior Backend Engineer - Remote @ Plentific - Jobs",
            f"{ASHBY}/plentific/1457ea09",
            "Senior Backend Engineer - Remote",
            "Plentific",
        ),
        (
            "Senior Backend Engineer (Python) - AI",  # the dash belongs to the role
            f"{ASHBY}/splitmetrics/ee454d6e",
            "Senior Backend Engineer (Python) - AI",
            "Splitmetrics",
        ),
        (
            "Senior Risk & Data Analyst - AI & Analytics - Bengaluru, India",
            "https://boards.greenhouse.io/samsara/jobs/7196103?gh_src=x",
            "Senior Risk & Data Analyst - AI & Analytics - Bengaluru, India",
            "Samsara",
        ),
        (
            "Senior Product Designer - The ECA International Group",
            f"{WORKABLE}/eca-global/j/10DA1785D0",
            "Senior Product Designer",
            "The ECA International Group",
        ),
        (
            "Senior Python Backend Engineer - Workana",
            f"{WORKABLE}/workana-premium/j/6DBDA1C1F6",
            "Senior Python Backend Engineer",
            "Workana",
        ),
    ],
)
def test_splits_role_and_company(title, url, role, company):
    p = posting_from_result({"title": title, "url": url, "content": ""})
    assert (p["title"], p["company"]) == (role, company)


@pytest.mark.parametrize(
    ("title", "url", "company"),
    [
        ("Research Engineer - AI", f"{ASHBY}/openai/1", "Openai"),
        ("Data Engineer - Platform", f"{LEVER}/datadog/1", "Datadog"),
    ],
)
def test_role_words_that_resemble_the_company_stay_in_the_role(title, url, company):
    p = posting_from_result({"title": title, "url": url, "content": ""})
    assert (p["title"], p["company"]) == (title, company)


def test_placeholder_title_uses_the_page_heading():
    p = posting_from_result(
        {
            "title": "page_title",
            "url": f"{GH}/capco/jobs/8472566",
            "content": "Back to jobs\n\n# Data Analyst\n\nJob Title: Data Analyst",
        }
    )
    assert (p["title"], p["company"]) == ("Data Analyst", "Capco")


def test_reads_the_location_section():
    content = "# Senior Data Analyst\n## Location\nBengaluru\n\n## Employment Type\n\nFull time"
    p = posting_from_result({"title": "Senior Data Analyst", "url": f"{ASHBY}/g2/9a3f", "content": content})
    assert (p["company"], p["location"]) == ("G2", "Bengaluru")


@pytest.mark.parametrize(
    ("title", "url", "content"),
    [
        ("Jobs at Sigmoid", f"{GH}/sigmoid/jobs/8507766002", "# Current openings at Sigmoid"),
        ("page_title", f"{GH}/arcanaanalytics?error=true", "# Careers at Arcana"),
        ("Acme", f"{ASHBY}/acme", "# Open roles"),
        ("page_title", f"{GH}/acme/jobs/1", "no heading, so no idea what the job is"),
    ],
)
def test_drops_pages_that_are_not_one_job(title, url, content):
    assert posting_from_result({"title": title, "url": url, "content": content}) is None


@pytest.mark.parametrize(
    ("url", "name"),
    [
        (f"{ASHBY}/sensor-tower/90447fde", "Sensor Tower"),
        (f"{WORKABLE}/devsinc-17/j/7B87", "Devsinc"),
        (f"{ASHBY}/OpenAI/1", "OpenAI"),
        (f"{ASHBY}/Acme%20Labs/1", "Acme Labs"),
        ("https://boards.greenhouse.io/embed/job_app?token=1", "Unknown"),
        ("https://example.com", "Unknown"),
    ],
)
def test_company_from_url(url, name):
    assert company_from_url(url) == name
