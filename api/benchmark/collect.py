"""Collect a year of public numbers for a batch of people. Runs on AWS Lambda, or from pipeline.py."""

import json
import os
from typing import Any

import boto3

from benchmark.github import ask_in_halves, node_id, query

QUERY = """
query($ids: [ID!]!, $from: DateTime!, $to: DateTime!) {
  nodes(ids: $ids) { ... on User { contributionsCollection(from: $from, to: $to) {
    totalCommitContributions totalPullRequestContributions totalIssueContributions
    totalPullRequestReviewContributions restrictedContributionsCount
    joinedGitHubContribution { occurredAt }
    contributionCalendar { weeks { contributionDays { date contributionCount } } }
  } } }
}
"""


def read_person(number: int, node: dict[str, Any] | None) -> dict[str, Any]:
    if not node:
        return {"id": number, "status": "Missing"}  # deleted since we found them
    stats = node["contributionsCollection"]
    joined = stats["joinedGitHubContribution"]
    days = [day for week in stats["contributionCalendar"]["weeks"] for day in week["contributionDays"]]
    return {
        "id": number,
        "status": "OK",
        "commits": stats["totalCommitContributions"],
        "pull_requests": stats["totalPullRequestContributions"],
        "issues": stats["totalIssueContributions"],
        "reviews": stats["totalPullRequestReviewContributions"],
        "private": stats["restrictedContributionsCount"],
        "joined": joined["occurredAt"][:10] if joined else None,
        # one count per day from January 1
        "days": [day["contributionCount"] for day in sorted(days, key=lambda day: day["date"])],
    }


def collect(numbers: list[int], end: str) -> list[dict[str, Any]]:
    """Everyone's numbers from January 1 to the end date."""

    def ask(some: list[int]) -> list[dict[str, Any]]:
        ids = [node_id(number) for number in some]
        data = query(QUERY, ids=ids, **{"from": f"{end[:4]}-01-01T00:00:00Z"}, to=f"{end}T23:59:59Z")
        return [read_person(number, node) for number, node in zip(some, data["nodes"], strict=True)]

    return ask_in_halves(numbers, ask, lambda number: {"id": number, "status": "Failed"})


def handler(event: dict[str, Any], context: Any) -> None:
    # sqs tries a batch again if this raises
    for record in event["Records"]:
        batch = json.loads(record["body"])
        people = collect(batch["ids"], batch["end"])
        # a repeated batch overwrites itself
        key = f"{batch['ids'][0]}.json"
        boto3.client("s3").put_object(Bucket=os.environ["BUCKET"], Key=key, Body=json.dumps(people))
        print(f"saved {len(people)} people, {sum(person['status'] != 'OK' for person in people)} without numbers")
