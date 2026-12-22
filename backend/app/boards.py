from urllib.parse import urlparse

# Kept separate from agent/apply_tool.py so the API image needs no agent deps.
_BOARDS = {
    "greenhouse.io": "Greenhouse",
    "lever.co": "Lever",
    "ashbyhq.com": "Ashby",
    "workable.com": "Workable",
    "myworkdayjobs.com": "Workday",
    "linkedin.com": "LinkedIn",
    "indeed.com": "Indeed",
}


def detect_board(url: str) -> str:
    host = (urlparse(url).netloc or "").lower()
    for domain, name in _BOARDS.items():
        if host == domain or host.endswith("." + domain):
            return name
    return "Other"
