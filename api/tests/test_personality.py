from datetime import date, timedelta
from typing import Any

import pytest

from app.personality import get_personality, longest_quiet_spell, outside_pull_requests

NEW_YEAR = date(2026, 1, 1)  # a Thursday


def make_recap(contributions: int = 100, **changes: Any) -> dict[str, Any]:
    """A year that matches nothing: all on weekdays, never two in a row, no single big day."""
    totals = {"commits": 0, "pull_requests": 0, "reviews": 0, "private": 0, "repos_with_commits": 0, "repos_created": 0}
    totals |= {name: changes.pop(name) for name in list(changes) if name in totals}
    each = contributions // 10
    counts = {NEW_YEAR + timedelta(weeks=week): each for week in range(10)}
    return {
        "totals": {"contributions": contributions, **totals},
        "longest_streak": 1,
        "busiest_days": {"count": each, "dates": [str(day) for day in counts]},
        "top_repo": None,
        "days": make_days(counts),
        **changes,
    }


def make_days(counts: dict[date, int]) -> list[dict[str, Any]]:
    return [{"date": str(day), "count": count} for day, count in counts.items()]


def one_day(count: int) -> dict[str, Any]:
    return {"busiest_days": {"count": count, "dates": ["2026-03-04"]}}


def weekend(count: int) -> dict[str, Any]:
    return {"days": make_days({NEW_YEAR: 100 - count, date(2026, 1, 3): count - 1, date(2026, 1, 4): 1})}


def quiet(days: int) -> dict[str, Any]:
    return {"days": make_days({NEW_YEAR: 50, NEW_YEAR + timedelta(days=days + 1): 50})}


def one_repo(commits: int) -> dict[str, Any]:
    return {"commits": 100, "top_repo": {"name": "a/b", "commits": commits}}


def pick(outside_prs: int = 0, **changes: Any) -> tuple[str, int]:
    recap = make_recap(**changes)
    result = get_personality(recap, outside_prs, recap["totals"]["commits"])
    assert result
    return result["name"], result["value"]


@pytest.mark.parametrize(
    ("name", "cutoff", "at", "below"),
    [
        ("one-hit-wonder", 25, one_day(25), one_day(24)),
        ("weekend-warrior", 40, weekend(40), weekend(39)),
        ("enigma", 50, {"private": 50}, {"private": 49}),
        ("backseat-driver", 25, {"reviews": 25}, {"reviews": 24}),
        ("streak-goblin", 21, {"longest_streak": 21}, {"longest_streak": 20}),
        ("good-samaritan", 10, {"outside_prs": 10}, {"outside_prs": 9}),
        ("serial-starter", 10, {"repos_created": 10}, {"repos_created": 9}),
        ("hibernator", 60, quiet(60), quiet(59)),
        ("repo-butterfly", 12, {"repos_with_commits": 12}, {"repos_with_commits": 11}),
        ("one-repo-monogamist", 90, one_repo(90), one_repo(89)),
    ],
)
def test_cutoffs(name: str, cutoff: int, at: dict[str, Any], below: dict[str, Any]) -> None:
    assert pick(**at) == (name, cutoff)
    assert pick(**below) == ("wildcard", 0)


def test_quiet_years() -> None:
    assert get_personality(make_recap(0, busiest_days=None), 0, 0) is None
    # ghost comes before everything else
    assert pick(contributions=11, longest_streak=11, private=11) == ("ghost", 11)
    assert pick(contributions=12) == ("wildcard", 0)


def test_shares_and_gaps_need_enough_contributions() -> None:
    for rule in (one_day(24), {"private": 24}, quiet(200)):
        assert pick(contributions=24, **rule) == ("wildcard", 0)
    assert pick(commits=24, top_repo={"name": "a/b", "commits": 24}) == ("wildcard", 0)


def test_furthest_past_its_cutoff_wins() -> None:
    assert pick(longest_streak=25, private=90) == ("enigma", 90)
    assert pick(longest_streak=40, private=60) == ("streak-goblin", 40)


def test_counts_stop_at_twice_the_cutoff() -> None:
    # without the limit, 40 repos would beat a share that cannot go any higher
    assert pick(private=100, repos_with_commits=400) == ("enigma", 100)


def test_ties_go_to_the_rarer_one() -> None:
    assert pick(outside_prs=10, longest_streak=21) == ("streak-goblin", 21)
    assert pick(repos_with_commits=30, repos_created=30) == ("serial-starter", 30)


def test_backseat_drivers_review_more_than_they_open() -> None:
    assert pick(reviews=50, pull_requests=50) == ("wildcard", 0)
    assert pick(reviews=50, pull_requests=49) == ("backseat-driver", 50)


def test_tied_big_days_are_not_one_hit() -> None:
    assert pick(busiest_days={"count": 40, "dates": ["2026-03-04", "2026-03-05"]}) == ("wildcard", 0)


def test_quiet_spell_needs_a_return() -> None:
    days = {NEW_YEAR + timedelta(days=i): 0 for i in range(300)}
    assert longest_quiet_spell(days) == 0
    days[NEW_YEAR + timedelta(days=100)] = 1
    assert longest_quiet_spell(days) == 0
    days[NEW_YEAR + timedelta(days=175)] = 1
    assert longest_quiet_spell(days) == 74


def test_outside_pull_requests_need_three_owners() -> None:
    def repo(owner: str, count: int, private: bool = False) -> dict[str, Any]:
        return {"repository": {"isPrivate": private, "owner": {"id": owner}}, "contributions": {"totalCount": count}}

    assert outside_pull_requests([repo("me", 9), repo("a", 5), repo("b", 4), repo("c", 1)], "me") == 10
    assert outside_pull_requests([repo("me", 9), repo("a", 50), repo("a", 5), repo("b", 4)], "me") == 0
    assert outside_pull_requests([repo("a", 5), repo("b", 4), repo("c", 1, private=True)], "me") == 0
    assert outside_pull_requests([], "me") == 0


def test_one_repo_only_counts_public_commits() -> None:
    # signed in, the total also has private commits, which the line does not talk about
    recap = make_recap(commits=500, top_repo={"name": "a/b", "commits": 95})
    assert get_personality(recap, 0, 100) == {"name": "one-repo-monogamist", "value": 95}
