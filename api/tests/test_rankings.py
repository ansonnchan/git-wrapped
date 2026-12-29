from datetime import date, timedelta
from typing import Any

import pytest

from app import rankings
from app.rankings import PERCENTS, get_rankings
from app.recap import build_recap, get_period
from tests.test_recap import make_collection, make_days


def steps(first: int) -> list[int]:
    """Beating 50% takes this many, and one more for each percent after."""
    return [first + number for number in range(len(PERCENTS))]


@pytest.fixture(autouse=True)
def fake_benchmark(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    # contributions needed grow by one a day. the crawl ended on December 29
    days = [
        {"people": 9, "contributions": steps(day), "active_days": steps(20), "longest_streak": steps(5)}
        for day in range(1, 364)
    ]
    benchmark = {"end": "2026-12-29", "pull_requests": steps(3), "days": days}
    monkeypatch.setattr(rankings, "load", lambda: benchmark)
    return benchmark


def numbers(contributions: int, active_days: int = 0, streak: int = 0, pull_requests: int = 0) -> dict[str, int]:
    return {
        "contributions": contributions, "active_days": active_days,
        "longest_streak": streak, "pull_requests": pull_requests,
    }  # fmt: skip


def test_leaves_out_the_bottom_half() -> None:
    end = date(2026, 12, 31)
    assert get_rankings(numbers(362, 19, 4, 2), False, end, True) == {}
    assert get_rankings(numbers(363, 20, 6, 9999), False, end, True) == {
        "contributions": 50, "active_days": 50, "longest_streak": 51, "pull_requests": 99,
    }  # fmt: skip


@pytest.mark.parametrize(
    ("end", "needed"),
    [
        (date(2027, 4, 10), 100),
        (date(2028, 2, 29), 59),  # same as February 28
        (date(2028, 3, 1), 60),
        (date(2026, 12, 29), 363),
        (date(2026, 12, 30), 363),  # after the crawl ended
        (date(2027, 12, 31), 363),
    ],
)
def test_compares_with_the_same_point_in_the_year(end: date, needed: int) -> None:
    assert "contributions" not in get_rankings(numbers(needed - 1), False, end, False)
    assert get_rankings(numbers(needed), False, end, False)["contributions"] == 50


def test_pull_requests_wait_for_the_end_of_the_year() -> None:
    assert "pull_requests" not in get_rankings(numbers(400, pull_requests=50), False, date(2027, 6, 1), False)


def test_only_ranks_active_people_from_2026(monkeypatch: pytest.MonkeyPatch) -> None:
    january = date(2027, 1, 1)
    assert get_rankings(numbers(1), False, january, False) == {"contributions": 50}
    # their one contribution was joining
    assert get_rankings(numbers(1), True, january, False) == {}
    # one a month: 11 is not enough in December, even with a great streak
    assert get_rankings(numbers(11, streak=11), False, date(2026, 12, 31), True) == {}
    assert get_rankings(numbers(12, streak=11), False, date(2026, 12, 31), True) == {"longest_streak": 56}
    assert get_rankings(numbers(9999), False, date(2025, 12, 31), True) == {}
    # the site still works before the crawl is done
    monkeypatch.setattr(rankings, "load", lambda: None)
    assert get_rankings(numbers(9999), False, january, False) == {}


def test_recaps_have_rankings_for_years_only() -> None:
    days = make_days(date(2026, 1, 1), *[2] * 365)
    current, previous = make_collection(days), make_collection({})
    year = get_period(2026, None, date(2027, 2, 1))
    assert build_recap("id", current, previous, year)["rankings"] == {
        "contributions": 99, "active_days": 99, "longest_streak": 99, "pull_requests": 50,
    }  # fmt: skip
    january = {day: count for day, count in days.items() if day < date(2026, 1, 1) + timedelta(days=31)}
    month = get_period(2026, 1, date(2027, 2, 1))
    assert build_recap("id", make_collection(january), previous, month)["rankings"] == {}
