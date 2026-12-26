from datetime import date
from typing import Any

from app.activity import count_states, stars
from app.recap import get_period

YEAR_2025 = get_period(2025, None, date(2026, 12, 26))


def make_stars(*dates: str, more: bool = False, private: bool = False) -> dict[str, Any]:
    return {
        "pageInfo": {"hasNextPage": more},
        "edges": [
            {"starredAt": f"{day}T23:59:59Z", "node": {"nameWithOwner": f"someone/{day}", "isPrivate": private}}
            for day in dates
        ],
    }


def test_stars_only_from_the_period() -> None:
    starred = make_stars("2026-01-01", "2025-12-31", "2025-01-01", "2024-12-31", more=True)
    assert stars(starred, YEAR_2025) == {
        "count": 2,
        "complete": True,
        "repos": ["someone/2025-12-31", "someone/2025-01-01"],
    }


def test_stars_when_the_list_is_cut_short() -> None:
    # reaches part of the period, so the real count may be higher
    partial = stars(make_stars("2026-01-01", "2025-06-01", more=True), YEAR_2025)
    assert partial == {"count": 1, "complete": False, "repos": ["someone/2025-06-01"]}
    # never reaches the period, so the count is unknown rather than 0
    assert stars(make_stars("2026-01-01", more=True), YEAR_2025) is None


def test_no_stars_and_private_stars() -> None:
    empty = {"count": 0, "complete": True, "repos": []}
    assert stars(make_stars(), YEAR_2025) == empty
    assert stars(make_stars("2025-06-01", private=True), YEAR_2025) == empty


def test_count_states() -> None:
    assert count_states(150, ["MERGED", "MERGED", "CLOSED"]) == {
        "total": 150,
        "counted": 3,
        "states": {"merged": 2, "closed": 1},
    }
