from collections import Counter
from typing import Any

from app.recap import Period


def stars(starred: dict[str, Any], period: Period) -> dict[str, Any] | None:
    """Repos starred in the period and still starred now. GitHub lists the newest first."""
    edges = starred["edges"]
    start, end = period.start.isoformat(), period.end.isoformat()
    repos = [
        edge["node"]["nameWithOwner"]
        for edge in edges
        if start <= edge["starredAt"][:10] <= end and not edge["node"]["isPrivate"]
    ]
    # older stars may be missing if the list stops before the period starts
    complete = not starred["pageInfo"]["hasNextPage"] or edges[-1]["starredAt"][:10] < start
    if not complete and not repos:
        return None
    return {"count": len(repos), "complete": complete, "repos": repos}


def count_states(total: int, states: list[str]) -> dict[str, Any]:
    """Counted is lower than total when GitHub returned only the latest 100."""
    return {"total": total, "counted": len(states), "states": {s.lower(): n for s, n in Counter(states).items()}}


def build_activity(user: dict[str, Any], period: Period) -> dict[str, Any]:
    collection = user["contributionsCollection"]
    pull_requests = collection["pullRequestContributions"]
    reviews = collection["pullRequestReviewContributions"]
    return {
        "stars": stars(user["starredRepositories"], period),
        "pull_requests": count_states(
            pull_requests["totalCount"], [node["pullRequest"]["state"] for node in pull_requests["nodes"]]
        ),
        "reviews": count_states(
            reviews["totalCount"], [node["pullRequestReview"]["state"] for node in reviews["nodes"]]
        ),
    }
