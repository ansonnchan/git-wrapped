from collections import Counter
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Callable

from app.comparisons import get_comparisons
from app.personality import get_personality, outside_pull_requests
from app.rankings import get_rankings

FIRST_YEAR = 1970  # commits can be dated before GitHub existed, but git dates start here
ONE_DAY = timedelta(days=1)


@dataclass(frozen=True)
class Period:
    month: int | None  # none for a whole year
    start: date
    end: date  # last day included, never later than today
    finished: bool
    previous_start: date
    previous_end: date

    @property
    def name(self) -> str:
        return f"{self.start:%Y-%m}" if self.month else f"{self.start:%Y}"


def get_period(year: int, month: int | None, today: date) -> Period:
    if not FIRST_YEAR <= year <= today.year or month not in (None, *range(1, 13)):
        raise ValueError("invalid period")

    start = date(year, month or 1, 1)
    if start > today:
        raise ValueError("period has not started")

    # day 28 + 4 days always lands in the next month
    next_start = (date(year, month or 12, 28) + timedelta(days=4)).replace(day=1)
    last_day = next_start - ONE_DAY
    previous_last_day = start - ONE_DAY
    previous_start = previous_last_day.replace(day=1) if month else date(year - 1, 1, 1)

    if last_day < today:
        return Period(month, start, last_day, True, previous_start, previous_last_day)

    # compare the same number of days, unless the previous period is shorter
    previous_end = min(previous_start + (today - start), previous_last_day)
    return Period(month, start, today, False, previous_start, previous_end)


def daily_counts(collection: dict[str, Any]) -> dict[date, int]:
    days = {
        date.fromisoformat(day["date"]): day["contributionCount"]
        for week in collection["contributionCalendar"]["weeks"]
        for day in week["contributionDays"]
    }
    # github counts joining as a contribution, but a year with nothing else is still empty
    if collection["joinedGitHubContribution"] and sum(days.values()) == 1:
        return dict.fromkeys(days, 0)
    return days


def longest_streak(days: dict[date, int]) -> int:
    longest = current = 0
    for day in sorted(days):
        current = current + 1 if days[day] else 0
        longest = max(longest, current)
    return longest


def busiest_days(days: dict[date, int]) -> dict[str, Any] | None:
    """Every day tied for the most contributions of any kind, not just commits."""
    most = max(days.values(), default=0)
    if most == 0:
        return None
    return {"count": most, "dates": [day.isoformat() for day in sorted(days) if days[day] == most]}


def daily_averages(days: dict[date, int], group: Callable[[date], str]) -> dict[str, float]:
    """Average contributions per day in each group, counting days with none."""
    groups: dict[str, list[int]] = {}
    for day in sorted(days):
        groups.setdefault(group(day), []).append(days[day])
    return {name: sum(counts) / len(counts) for name, counts in groups.items()}


def highest(averages: dict[str, float]) -> dict[str, Any] | None:
    if not any(averages.values()):
        return None
    name = max(averages, key=lambda n: averages[n])
    return {"name": name, "average": round(averages[name], 1)}


def top_repo(commit_repos: list[dict[str, Any]]) -> dict[str, Any] | None:
    public = [item for item in commit_repos if not item["repository"]["isPrivate"]]
    if not public:
        return None
    top = max(public, key=lambda item: item["contributions"]["totalCount"])
    return {"name": top["repository"]["nameWithOwner"], "commits": top["contributions"]["totalCount"]}


def top_languages(commit_repos: list[dict[str, Any]], limit: int = 5) -> list[dict[str, Any]]:
    """Split each repo's commits across its languages by share of code."""
    weights: Counter[str] = Counter()
    colors: dict[str, str | None] = {}
    for item in commit_repos:
        languages = item["repository"]["languages"]
        # token cannot see private repos; skip them anyway in case it is ever swapped
        if item["repository"]["isPrivate"] or not languages["totalSize"]:
            continue
        for edge in languages["edges"]:
            name = edge["node"]["name"]
            colors[name] = edge["node"]["color"]
            weights[name] += item["contributions"]["totalCount"] * edge["size"] / languages["totalSize"]

    total = sum(weights.values())
    return [
        {"name": name, "color": colors[name], "percent": round(100 * weight / total, 1)}
        for name, weight in weights.most_common(limit)
    ]


def totals(collection: dict[str, Any], days: dict[date, int]) -> dict[str, int]:
    return {
        "contributions": sum(days.values()),
        "commits": collection["totalCommitContributions"],
        "pull_requests": collection["totalPullRequestContributions"],
        "issues": collection["totalIssueContributions"],
        "reviews": collection["totalPullRequestReviewContributions"],
        "private": collection["restrictedContributionsCount"],
        "repos_with_commits": collection["totalRepositoriesWithContributedCommits"],
        "repos_created": collection["repositoryContributions"]["totalCount"],
    }


def build_recap(
    user_id: str,
    current: dict[str, Any],
    previous: dict[str, Any],
    period: Period,
    public: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Pass the public totals when the data came from the user's own token, which mixes private work in."""
    days = daily_counts(current)
    current_totals = totals(current, days)
    public_commits = current_totals["commits"]
    if public:
        public_commits = public["commits"]
        # github stops saying how much was private, so compare with what everyone can see
        visible = public["contributions"] - public["private"]
        current_totals["private"] = max(current_totals["contributions"] - visible, 0)
    created = current["repositoryContributions"]["nodes"]
    commit_repos = current["commitContributionsByRepository"]
    month_averages = daily_averages(days, lambda day: day.strftime("%B"))
    recap: dict[str, Any] = {
        "start": period.start.isoformat(),
        "end": period.end.isoformat(),
        "finished": period.finished,
        "totals": current_totals,
        "previous_totals": totals(previous, daily_counts(previous)),
        # signed in, github counts new private repos but hides them, so we cannot tell if they are empty
        "empty_repos_created": None if None in created else sum(node["repository"]["isEmpty"] for node in created),
        "longest_streak": longest_streak(days),
        "busiest_days": busiest_days(days),
        "active_days": sum(count > 0 for count in days.values()),
        "top_weekday": highest(daily_averages(days, lambda day: day.strftime("%A"))),
        "top_month": highest(month_averages),
        "month_averages": {month: round(average, 1) for month, average in month_averages.items()},
        "top_repo": top_repo(commit_repos),
        "languages": top_languages(commit_repos),
        "comparisons": get_comparisons(current_totals["contributions"]),
        "days": [{"date": day.isoformat(), "count": days[day]} for day in sorted(days)],
    }
    # the cutoffs are for whole years, so wait until a year is nearly over
    too_early = period.month is not None or (not period.finished and period.end.month < 12)
    outside = outside_pull_requests(current["pullRequestContributionsByRepository"], user_id)
    recap["personality"] = None if too_early else get_personality(recap, outside, public_commits)
    numbers = current_totals | {"active_days": recap["active_days"], "longest_streak": recap["longest_streak"]}
    joined = current["joinedGitHubContribution"] is not None
    recap["rankings"] = {} if period.month else get_rankings(numbers, joined, period.end, period.finished)
    return recap
