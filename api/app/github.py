import os
from datetime import date
from typing import Any

import httpx

from app.recap import Period


class UserNotFound(Exception):
    pass


class GitHubError(Exception):
    pass


RECAP_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!, $previousFrom: DateTime!, $previousTo: DateTime!) {
  user(login: $login) {
    databaseId login avatarUrl
    current: contributionsCollection(from: $from, to: $to) {
      ...Totals contributionYears
      repositoryContributions(first: 100) { totalCount nodes { repository { isEmpty } } }
      commitContributionsByRepository(maxRepositories: 100) {
        contributions { totalCount }
        repository {
          nameWithOwner isPrivate
          languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
            totalSize edges { size node { name color } }
          }
        }
      }
    }
    previous: contributionsCollection(from: $previousFrom, to: $previousTo) {
      ...Totals
      repositoryContributions { totalCount }
    }
  }
}
fragment Totals on ContributionsCollection {
  totalCommitContributions totalPullRequestContributions totalIssueContributions
  totalPullRequestReviewContributions totalRepositoriesWithContributedCommits restrictedContributionsCount
  joinedGitHubContribution { occurredAt }
  contributionCalendar { weeks { contributionDays { date contributionCount } } }
}
"""

ACTIVITY_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    starredRepositories(first: 100, orderBy: {field: STARRED_AT, direction: DESC}) {
      pageInfo { hasNextPage } edges { starredAt node { nameWithOwner isPrivate } }
    }
    contributionsCollection(from: $from, to: $to) {
      pullRequestContributions(first: 100) { totalCount nodes { pullRequest { state } } }
      pullRequestReviewContributions(first: 100) { totalCount nodes { pullRequestReview { state } } }
    }
  }
}
"""


def query_user(query: str, **variables: str) -> dict[str, Any]:
    try:
        response = httpx.post(
            "https://api.github.com/graphql",
            json={"query": query, "variables": variables},
            headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
            timeout=20,
        )
        response.raise_for_status()
        body = response.json()
    except (httpx.HTTPError, ValueError) as error:
        raise GitHubError(f"request failed: {type(error).__name__}") from error

    # queries that are too heavy return 200 with errors and missing data, so any error is a failure
    if errors := body.get("errors"):
        types = [error.get("type") for error in errors]
        if types == ["NOT_FOUND"]:
            raise UserNotFound
        raise GitHubError(f"GraphQL errors: {types}")
    return body["data"]["user"]


def start_of(day: date) -> str:
    return f"{day}T00:00:00Z"


def end_of(day: date) -> str:
    return f"{day}T23:59:59Z"


def fetch_recap(login: str, period: Period) -> dict[str, Any]:
    return query_user(
        RECAP_QUERY,
        login=login,
        **{"from": start_of(period.start)},
        to=end_of(period.end),
        previousFrom=start_of(period.previous_start),
        previousTo=end_of(period.previous_end),
    )


def fetch_activity(login: str, period: Period) -> dict[str, Any]:
    return query_user(ACTIVITY_QUERY, login=login, **{"from": start_of(period.start)}, to=end_of(period.end))


def fetch_nearest_active_year(login: str, year: int, years: list[int]) -> int | None:
    """Somewhere to send people from an empty year. Newer years win a tie."""
    # only the four closest, since more at once is too heavy for busy accounts
    closest = sorted((y for y in years if y != year), key=lambda y: (abs(y - year), -y))[:4]
    if not closest:
        return None
    fields = "".join(
        f'y{y}: contributionsCollection(from: "{y}-01-01T00:00:00Z", to: "{y}-12-31T23:59:59Z")'
        "{ contributionCalendar { totalContributions } joinedGitHubContribution { occurredAt } }"
        for y in closest
    )
    user = query_user("query($login: String!) { user(login: $login) {" + fields + "} }", login=login)
    for y in closest:
        joined = 1 if user[f"y{y}"]["joinedGitHubContribution"] else 0
        if user[f"y{y}"]["contributionCalendar"]["totalContributions"] > joined:
            return y
    return None
