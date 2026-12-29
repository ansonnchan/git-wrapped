from datetime import date, timedelta
from typing import Any

import pytest

from app.recap import (
    build_recap,
    busiest_days,
    daily_averages,
    daily_counts,
    get_period,
    highest,
    longest_streak,
    top_languages,
    top_repo,
)


def make_days(start: date, *counts: int) -> dict[date, int]:
    return {start + timedelta(days=i): count for i, count in enumerate(counts)}


def make_collection(days: dict[date, int], joined: str | None = None) -> dict[str, Any]:
    return {
        "contributionCalendar": {
            "weeks": [{"contributionDays": [{"date": str(d), "contributionCount": c} for d, c in days.items()]}]
        },
        "joinedGitHubContribution": {"occurredAt": joined} if joined else None,
        "totalCommitContributions": 4,
        "totalPullRequestContributions": 3,
        "totalIssueContributions": 2,
        "totalPullRequestReviewContributions": 1,
        "restrictedContributionsCount": 0,
        "totalRepositoriesWithContributedCommits": 1,
        "repositoryContributions": {
            "totalCount": 2,
            "nodes": [{"repository": {"isEmpty": True}}, {"repository": {"isEmpty": False}}],
        },
        "commitContributionsByRepository": [],
        "pullRequestContributionsByRepository": [],
    }


def make_repo(commits: int, private: bool = False, **sizes: int) -> dict[str, Any]:
    return {
        "contributions": {"totalCount": commits},
        "repository": {
            "nameWithOwner": f"someone/repo-{commits}",
            "isPrivate": private,
            "languages": {
                "totalSize": sum(sizes.values()),
                "edges": [{"size": size, "node": {"name": name, "color": None}} for name, size in sizes.items()],
            },
        },
    }


@pytest.mark.parametrize(
    ("year", "month", "today", "end", "finished", "previous_start", "previous_end"),
    [
        # Finished periods compare with the whole previous one.
        (2024, None, "2026-05-01", "2024-12-31", True, "2023-01-01", "2023-12-31"),
        (2026, 1, "2026-05-01", "2026-01-31", True, "2025-12-01", "2025-12-31"),
        (2024, 2, "2026-05-01", "2024-02-29", True, "2024-01-01", "2024-01-31"),
        # Unfinished periods compare the same number of days.
        (2027, None, "2027-02-10", "2027-02-10", False, "2026-01-01", "2026-02-10"),
        (2028, None, "2028-03-01", "2028-03-01", False, "2027-01-01", "2027-03-02"),
        # The previous period is too short to match.
        (2026, 3, "2026-03-31", "2026-03-31", False, "2026-02-01", "2026-02-28"),
        (2028, None, "2028-12-31", "2028-12-31", False, "2027-01-01", "2027-12-31"),
        # The first and last moments of a period.
        (2027, None, "2027-01-01", "2027-01-01", False, "2026-01-01", "2026-01-01"),
        (2026, None, "2026-12-31", "2026-12-31", False, "2025-01-01", "2025-12-31"),
        (2026, None, "2027-01-01", "2026-12-31", True, "2025-01-01", "2025-12-31"),
    ],
)
def test_period(
    year: int, month: int | None, today: str, end: str, finished: bool, previous_start: str, previous_end: str
) -> None:
    period = get_period(year, month, date.fromisoformat(today))
    assert period.start == date(year, month or 1, 1)
    assert period.finished is finished
    assert [str(period.end), str(period.previous_start), str(period.previous_end)] == [
        end,
        previous_start,
        previous_end,
    ]


@pytest.mark.parametrize(("year", "month"), [(2027, None), (2026, 12), (1969, None), (2026, 0), (2026, 13)])
def test_invalid_period(year: int, month: int | None) -> None:
    with pytest.raises(ValueError):
        get_period(year, month, date(2026, 11, 30))


def test_streak() -> None:
    start = date(2026, 2, 26)
    assert longest_streak(make_days(start, 1, 0, 2, 1, 5, 0, 1)) == 3
    assert longest_streak(make_days(start, 0, 1, 1)) == 2
    assert longest_streak(make_days(start, 0, 0)) == 0


def test_busiest_days_include_ties() -> None:
    assert busiest_days(make_days(date(2026, 1, 1), 7, 1, 7)) == {"count": 7, "dates": ["2026-01-01", "2026-01-03"]}
    assert busiest_days(make_days(date(2026, 1, 1), 0, 0)) is None
    assert busiest_days({}) is None


def test_joining_counts_unless_it_is_all_there_is() -> None:
    joined = "2026-01-02T18:00:00Z"
    assert list(daily_counts(make_collection(make_days(date(2026, 1, 1), 1, 2, 0), joined)).values()) == [1, 2, 0]
    assert list(daily_counts(make_collection(make_days(date(2026, 1, 1), 0, 1, 0), joined)).values()) == [0, 0, 0]
    # one contribution in a later year is real
    assert list(daily_counts(make_collection(make_days(date(2026, 1, 1), 0, 1, 0))).values()) == [0, 1, 0]


def test_averages_count_quiet_days() -> None:
    # jan 30 to feb 2: february only has two days so far
    averages = daily_averages(make_days(date(2026, 1, 30), 4, 0, 3, 3), lambda day: day.strftime("%B"))
    assert averages == {"January": 2, "February": 3}
    assert highest(averages) == {"name": "February", "average": 3}
    assert highest({"January": 0}) is None


def test_top_repo_is_never_private() -> None:
    assert top_repo([make_repo(3), make_repo(8), make_repo(99, private=True)]) == {
        "name": "someone/repo-8",
        "commits": 8,
    }
    assert top_repo([make_repo(99, private=True)]) is None


def test_languages_are_weighted_by_commits() -> None:
    repos = [make_repo(30, Python=50, HTML=50), make_repo(10, Go=9000), make_repo(5), make_repo(99, private=True, C=1)]
    assert [(item["name"], item["percent"]) for item in top_languages(repos)] == [
        ("Python", 37.5),
        ("HTML", 37.5),
        ("Go", 25.0),
    ]
    assert top_languages([]) == []


def test_recap_for_someone_who_only_joined() -> None:
    today = date(2026, 1, 2)
    current = make_collection(make_days(date(2026, 1, 1), 0, 1), "2026-01-02T18:00:00Z")
    recap = build_recap("U_1", current, make_collection({}), get_period(2026, None, today))
    assert recap["totals"]["contributions"] == 0
    assert recap["longest_streak"] == 0
    assert recap["busiest_days"] is None
    assert recap["active_days"] == 0
    assert recap["top_weekday"] is None
    assert recap["top_repo"] is None
    assert recap["comparisons"] == []
    assert recap["empty_repos_created"] == 1
    assert recap["personality"] is None


@pytest.mark.parametrize(("today", "has_one"), [("2026-11-30", False), ("2026-12-01", True), ("2027-01-01", True)])
def test_personality_waits_until_december(today: str, has_one: bool) -> None:
    current = make_collection(make_days(date(2026, 1, 1), 5))
    recap = build_recap("U_1", current, make_collection({}), get_period(2026, None, date.fromisoformat(today)))
    assert (recap["personality"] is not None) == has_one


def test_new_private_repos_are_counted_but_hidden() -> None:
    current = make_collection(make_days(date(2026, 1, 1), 5))
    current["repositoryContributions"]["nodes"].append(None)
    recap = build_recap("U_1", current, make_collection({}), get_period(2026, None, date(2026, 1, 2)))
    assert recap["totals"]["repos_created"] == 2
    assert recap["empty_repos_created"] is None
