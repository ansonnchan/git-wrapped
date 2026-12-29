from datetime import date
from itertools import pairwise
from typing import Any

GHOST_BELOW = 12  # less than one a month
ENOUGH = 25  # shares and gaps mean little with only a few contributions
OUTSIDE_OWNERS = 3  # so pull requests to one employer do not count as charity
STRONGEST = 2  # a share can only reach about twice its cutoff, so counts stop there too


def percent(part: int, whole: int) -> int:
    """Rounded down, and 0 when there is too little to judge."""
    return min(100 * part // whole, 100) if whole >= ENOUGH else 0


def longest_quiet_spell(days: dict[date, int]) -> int:
    """Days with nothing between two active days, so the start and end of the year do not count."""
    active = sorted(day for day, count in days.items() if count)
    return max(((after - before).days - 1 for before, after in pairwise(active)), default=0)


def outside_pull_requests(pull_request_repos: list[dict[str, Any]], user_id: str) -> int:
    """Pull requests outside the user's own account, or 0 if they all went to one or two owners."""
    outside = [
        (item["repository"]["owner"]["id"], item["contributions"]["totalCount"])
        for item in pull_request_repos
        if not item["repository"]["isPrivate"] and item["repository"]["owner"]["id"] != user_id
    ]
    return sum(count for _, count in outside) if len({owner for owner, _ in outside}) >= OUTSIDE_OWNERS else 0


def get_personality(recap: dict[str, Any], outside_prs: int, public_commits: int) -> dict[str, Any] | None:
    """The personality for a year, with the number that earned it."""
    totals = recap["totals"]
    contributions = totals["contributions"]
    if contributions == 0:
        return None
    if contributions < GHOST_BELOW:
        return {"name": "ghost", "value": contributions}

    days = {date.fromisoformat(day["date"]): day["count"] for day in recap["days"]}
    weekend = sum(count for day, count in days.items() if day.weekday() >= 5)
    busiest = recap["busiest_days"]
    one_day = busiest["count"] if len(busiest["dates"]) == 1 else 0
    reviews = totals["reviews"] if totals["reviews"] > totals["pull_requests"] else 0
    quiet = longest_quiet_spell(days) if contributions >= ENOUGH else 0
    top_repo = recap["top_repo"]["commits"] if recap["top_repo"] else 0

    # name, value, cutoff. rarest first, because the first one wins a tie
    rules = [
        ("one-hit-wonder", percent(one_day, contributions), 25),
        ("weekend-warrior", percent(weekend, contributions), 40),
        ("enigma", percent(totals["private"], contributions), 50),
        ("backseat-driver", reviews, 25),
        ("streak-goblin", recap["longest_streak"], 21),
        ("good-samaritan", outside_prs, 10),
        ("serial-starter", totals["repos_created"], 10),
        ("hibernator", quiet, 60),
        ("repo-butterfly", totals["repos_with_commits"], 12),
        ("one-repo-monogamist", percent(top_repo, public_commits), 90),
    ]
    matches = [rule for rule in rules if rule[1] >= rule[2]]
    if not matches:
        return {"name": "wildcard", "value": 0}
    name, value, _ = max(matches, key=lambda rule: min(rule[1] / rule[2], STRONGEST))
    return {"name": name, "value": value}
