"""Read a job posting out of a raw search result with plain rules, no model.

Used when Gemini is too busy to do the clean-up. Each job board writes its page
titles in one fixed way, and the company is the first part of the URL path:

  Greenhouse  Job Application for <role> at <company>    /<company>/jobs/<id>
  Lever       <company> - <role>                         /<company>/<id>
  Ashby       <role> @ <company> - Jobs                  /<company>/<id>
  Workable    <role> - <company>                         /<company>/j/<id>
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, unquote, urlparse

UNKNOWN = "Unknown"
_NO_TITLE = {"", "page_title", "untitled"}  # some Greenhouse pages really are titled "page_title"
_LISTING = re.compile(r"^(jobs|careers|current openings|open positions) at\b", re.IGNORECASE)
_HEADING = re.compile(r"^#\s+(.+)$", re.MULTILINE)
_LOCATION = re.compile(r"^#+ Location\s*\n+([^\n#]+)", re.MULTILINE)


def _slug(url: str) -> str:
    parts = [p for p in urlparse(url).path.split("/") if p]
    return unquote(parts[0]) if parts and parts[0] != "embed" else ""


def company_from_url(url: str) -> str:
    """'sensor-tower' -> 'Sensor Tower', 'devsinc-17' -> 'Devsinc'."""
    slug = re.sub(r"[-_]\d+$", "", _slug(url))
    words = re.split(r"[-_\s]+", slug)
    return " ".join(w if any(c.isupper() for c in w) else w[:1].upper() + w[1:] for w in words) or UNKNOWN


def _names_company(name: str, slug: str) -> bool:
    """Is `name` the company in the URL, rather than part of the job title?"""
    slug_words = re.findall(r"[a-z0-9]+", slug.lower())
    words = [w for w in re.findall(r"[a-z0-9]+", name.lower()) if w not in ("the", "careers", "inc", "ltd")]
    # Prefix or whole word only: "AI" is not OpenAI, "Data Engineer" is not Datadog.
    return bool(words) and ("".join(slug_words).startswith("".join(words)) or words[0] in slug_words)


def _split_title(title: str, url: str) -> tuple[str, str]:
    """(role, company) from a page title. Company is '' if the title does not say."""
    if m := re.match(r"^Job Application for (.+) at (.+)$", title):
        return re.sub(r" at Careers$", "", m[1]), m[2]
    if m := re.match(r"^(.+) @ (.+?)(?: - Jobs)?$", title):
        return m[1], m[2]
    # A dash is as likely to be part of the role, so the URL has to agree.
    slug = _slug(url)
    if (m := re.match(r"^(.+?) - (.+)$", title)) and _names_company(m[1], slug):
        return m[2], m[1]
    if (m := re.match(r"^(.+) [-|] (.+)$", title)) and _names_company(m[2], slug):
        return m[1], re.sub(r" Careers$", "", m[2])
    return title, ""


def posting_from_result(result: dict) -> dict | None:
    """title/company/location/url/description, or None for a page that is not one job."""
    url, content = result.get("url", ""), result.get("content", "")
    parsed = urlparse(url)
    # /acme alone is the board's front page; error=true is where expired jobs land.
    if len([p for p in parsed.path.split("/") if p]) < 2 or "error" in parse_qs(parsed.query):
        return None

    heading = m[1].strip() if (m := _HEADING.search(content)) else ""
    title = result.get("title", "").strip()
    if title.lower() in _NO_TITLE:
        title = heading
    if not title or _LISTING.match(title) or _LISTING.match(heading):
        return None

    role, company = _split_title(title, url)
    location = m[1].strip() if (m := _LOCATION.search(content)) else ""
    return {
        "title": role.strip(),
        "company": company.strip() or company_from_url(url),
        "location": location,
        "url": url,
        "description": content,
    }
