import pytest

from app.boards import detect_board


@pytest.mark.parametrize(
    ("url", "board"),
    [
        ("https://boards.greenhouse.io/acme/jobs/1", "Greenhouse"),
        ("https://job-boards.greenhouse.io/acme/jobs/1", "Greenhouse"),
        ("https://jobs.lever.co/acme/abc", "Lever"),
        ("https://jobs.ashbyhq.com/acme/abc", "Ashby"),
        ("https://apply.workable.com/acme/j/ABC", "Workable"),
        ("https://acme.wd5.myworkdayjobs.com/en-US/x", "Workday"),
        ("https://example.com/careers", "Other"),
        ("https://notgreenhouse.io/x", "Other"),
        ("", "Other"),
    ],
)
def test_detect_board(url, board):
    assert detect_board(url) == board
