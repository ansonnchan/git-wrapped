import os
import time
from datetime import date
from typing import Any

import httpx

from app import quota
from app.log import count
from app.recap import Period


class UserNotFound(Exception):
    pass


class GitHubError(Exception):
    pass


class SignInExpired(Exception):
    """GitHub no longer accepts this visitor's token."""


class GitHubPaused(GitHubError):
    """GitHub asked us to slow down, or our allowance is low."""


USER_QUERY = """
query($login: String!) {
  user(login: $login) { id login avatarUrl contributionsCollection { contributionYears } }
}
"""

# these use the ID because usernames can be renamed and taken by someone else
RECAP_QUERY = """
query($id: ID!, $from: DateTime!, $to: DateTime!, $previousFrom: DateTime!, $previousTo: DateTime!) {
  user: node(id: $id) { ... on User {
    isViewer
    current: contributionsCollection(from: $from, to: $to) {
      ...Totals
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
      pullRequestContributionsByRepository(maxRepositories: 100) {
        contributions { totalCount } repository { isPrivate owner { id } }
      }
    }
    previous: contributionsCollection(from: $previousFrom, to: $previousTo) {
      ...Totals
      repositoryContributions { totalCount }
    }
  } }
}
fragment Totals on ContributionsCollection {
  totalCommitContributions totalPullRequestContributions totalIssueContributions
  totalPullRequestReviewContributions totalRepositoriesWithContributedCommits restrictedContributionsCount
  joinedGitHubContribution { occurredAt }
  contributionCalendar { weeks { contributionDays { date contributionCount } } }
}
"""

ACTIVITY_QUERY = """
query($id: ID!, $from: DateTime!, $to: DateTime!) {
  user: node(id: $id) { ... on User {
    starredRepositories(first: 100, orderBy: {field: STARRED_AT, direction: DESC}) {
      pageInfo { hasNextPage } edges { starredAt node { nameWithOwner isPrivate } }
    }
    contributionsCollection(from: $from, to: $to) {
      pullRequestContributions(first: 100) { totalCount nodes { pullRequest { state } } }
      pullRequestReviewContributions(first: 100) { totalCount nodes { pullRequestReview { state } } }
    }
  } }
}
"""


def query_user(query: str, visitor_token: str | None = None, **variables: str) -> dict[str, Any]:
    start = time.perf_counter()
    try:
        response = httpx.post(
            "https://api.github.com/graphql",
            json={"query": query, "variables": variables},
            headers={
                "Authorization": f"Bearer {visitor_token or os.environ['GITHUB_TOKEN']}",
                "Time-Zone": "UTC",  # without this, github groups days by US time
            },
            timeout=12,  # github gives up on a query after 10
        )
    except httpx.HTTPError as error:
        raise GitHubError(f"request failed: {type(error).__name__}") from error
    finally:
        count("github_calls")
        count("github_ms", round((time.perf_counter() - start) * 1000))
    try:
        body = response.json()
    except ValueError:
        body = {}

    refused = quota.is_refused(response.status_code, body.get("errors") or [])
    if visitor_token and response.status_code == 401:
        raise SignInExpired
    if visitor_token and refused:
        # this is their own limit, so do not pause everyone else
        raise GitHubError(f"refused a visitor's token with status {response.status_code}")
    if not visitor_token and (seconds := quota.seconds_to_pause(refused, response.headers)):
        quota.pause(seconds)
    if refused:
        raise GitHubPaused(f"refused with status {response.status_code}")
    if response.status_code != 200 or not body:
        raise GitHubError(f"unexpected response, status {response.status_code}")

    # queries that are too heavy return 200 with errors and missing data, so any error is a failure
    if errors := body.get("errors"):
        types = [error.get("type") for error in errors]
        if types == ["NOT_FOUND"]:
            raise UserNotFound
        raise GitHubError(f"GraphQL errors: {types}")
    if not (user := body["data"]["user"]):
        raise GitHubError("no user in the response")
    return user


def start_of(day: date) -> str:
    return f"{day}T00:00:00Z"


def end_of(day: date) -> str:
    return f"{day}T23:59:59Z"


def fetch_user(login: str) -> dict[str, Any]:
    user = query_user(USER_QUERY, login=login)
    return {
        "id": user["id"],
        "login": user["login"],
        "avatar": user["avatarUrl"],
        # every year since they joined, plus any with older commits
        "years": sorted(user["contributionsCollection"]["contributionYears"], reverse=True),
    }


def fetch_recap(user_id: str, period: Period, visitor_token: str | None = None) -> dict[str, Any]:
    return query_user(
        RECAP_QUERY,
        visitor_token,
        id=user_id,
        **{"from": start_of(period.start)},
        to=end_of(period.end),
        previousFrom=start_of(period.previous_start),
        previousTo=end_of(period.previous_end),
    )


def fetch_activity(user_id: str, period: Period) -> dict[str, Any]:
    return query_user(ACTIVITY_QUERY, id=user_id, **{"from": start_of(period.start)}, to=end_of(period.end))


def fetch_nearest_active_year(user_id: str, year: int, years: list[int]) -> int | None:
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
    user = query_user("query($id: ID!) { user: node(id: $id) { ... on User {" + fields + "} } }", id=user_id)
    for y in closest:
        joined = 1 if user[f"y{y}"]["joinedGitHubContribution"] else 0
        if user[f"y{y}"]["contributionCalendar"]["totalContributions"] > joined:
            return y
    return None
