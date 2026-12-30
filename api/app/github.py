import os
import time
from datetime import date
from typing import Any

import httpx

from app import quota
from app.db import carry_on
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
        left = response.headers.get("x-ratelimit-remaining", "unknown")
        print(f"pausing all GitHub requests for {seconds} seconds: status {response.status_code}, {left} points left")
        if response.status_code == 401:
            print("GitHub did not accept GITHUB_TOKEN. it may have expired")
        with carry_on():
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
    if not (user := (body.get("data") or {}).get("user")):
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
