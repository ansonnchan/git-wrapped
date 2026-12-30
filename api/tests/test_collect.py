import json
import sqlite3
import time
from datetime import date
from typing import Any

import boto3
import httpx
import pytest
from moto import mock_aws

from benchmark import collect, find, github, pipeline

END = "2026-01-10"


def person(number: int) -> dict[str, Any]:
    # weeks out of order, to check that days are sorted
    days = [{"date": f"2026-01-{day:02}", "contributionCount": number * day} for day in range(1, 11)]
    return {
        "contributionsCollection": {
            "totalCommitContributions": number,
            "totalPullRequestContributions": 2,
            "totalIssueContributions": 3,
            "totalPullRequestReviewContributions": 4,
            "restrictedContributionsCount": 5,
            "joinedGitHubContribution": {"occurredAt": "2026-01-02T08:00:00Z"} if number == 3 else None,
            "contributionCalendar": {"weeks": [{"contributionDays": days[5:]}, {"contributionDays": days[:5]}]},
        }
    }


def saved(number: int) -> dict[str, Any]:
    return collect.read_person(number, person(number))


@pytest.fixture
def periods(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    """A fake GitHub where account 7 is too busy and account 9 was deleted. Returns the dates asked for."""
    numbers = {github.node_id(number): number for number in range(1, 200)}
    asked: list[tuple[str, str]] = []

    def post(url: str, json: dict[str, Any], **kwargs: Any) -> httpx.Response:
        assert kwargs["headers"]["Time-Zone"] == "UTC"  # the website counts days in utc too
        variables = json["variables"]
        asked.append((variables["from"], variables["to"]))
        people = [numbers[node_id] for node_id in variables["ids"]]
        if 7 in people:
            return httpx.Response(502)
        nodes = [None if number == 9 else person(number) for number in people]
        return httpx.Response(200, json={"data": {"nodes": nodes}})

    monkeypatch.setenv("GITHUB_TOKEN", "fake")
    monkeypatch.setattr(httpx, "post", post)
    monkeypatch.setattr(time, "sleep", lambda seconds: None)
    return asked


@pytest.fixture
def database() -> sqlite3.Connection:
    database = find.open_database(":memory:")
    pipeline.create_table(database)
    people = [(number, "User", 1) for number in range(1, 51)]
    database.executemany("INSERT INTO accounts VALUES (?, ?, ?)", [*people, (60, "User", 0), (61, "Missing", None)])
    return database


def rows(database: sqlite3.Connection) -> dict[int, tuple[Any, ...]]:
    return {row[0]: row[1:] for row in database.execute("SELECT * FROM years")}


def test_reads_a_person() -> None:
    assert saved(3) == {
        "id": 3, "status": "OK", "commits": 3, "pull_requests": 2, "issues": 3, "reviews": 4, "private": 5,
        "joined": "2026-01-02", "days": [3, 6, 9, 12, 15, 18, 21, 24, 27, 30],
    }  # fmt: skip


def test_one_bad_account_does_not_lose_the_others(periods: list[tuple[str, str]]) -> None:
    people = collect.collect([6, 7, 8, 9], END)
    assert people == [saved(6), {"id": 7, "status": "Failed"}, saved(8), {"id": 9, "status": "Missing"}]
    assert set(periods) == {("2026-01-01T00:00:00Z", "2026-01-10T23:59:59Z")}


@pytest.mark.parametrize(
    ("today", "expected"),
    [(date(2026, 12, 30), "2026-12-29"), (date(2027, 1, 1), "2026-12-31"), (date(2027, 1, 5), "2026-12-31")],
)
def test_ends_on_the_last_full_day(today: date, expected: str) -> None:
    assert pipeline.last_full_day(today) == expected


def test_collects_here_without_repeats(periods: list[tuple[str, str]], database: sqlite3.Connection) -> None:
    pipeline.save(database, [saved(1)])
    pipeline.collect_here(database, END)
    people = rows(database)
    assert set(people) == set(range(1, 51))
    assert people[3] == ("OK", 3, 2, 3, 4, 5, "2026-01-02", json.dumps(saved(3)["days"]))
    assert people[7][0] == "Failed"
    asked = len(periods)
    pipeline.collect_here(database, END)
    assert len(periods) == asked


@mock_aws
def test_goes_through_aws_and_back(
    monkeypatch: pytest.MonkeyPatch, periods: list[tuple[str, str]], database: sqlite3.Connection
) -> None:
    monkeypatch.setenv("BUCKET", "results")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    sqs, s3 = boto3.client("sqs"), boto3.client("s3")
    s3.create_bucket(Bucket="results")
    queue = sqs.create_queue(QueueName="crawl.fifo", Attributes={"FifoQueue": "true"})["QueueUrl"]

    pipeline.send(database, queue, END)
    done = 0
    while messages := sqs.receive_message(QueueUrl=queue).get("Messages"):
        for message in messages:
            event = {"Records": [{"body": message["Body"]}]}
            collect.handler(event, None)
            collect.handler(event, None)  # sqs can deliver a message twice
            sqs.delete_message(QueueUrl=queue, ReceiptHandle=message["ReceiptHandle"])
            done += 1
    assert done == 3  # 50 people, 20 at a time

    pipeline.download(database, "results")
    through_aws = rows(database)
    assert set(through_aws) == set(range(1, 51))
    assert pipeline.batches(database) == []

    # collecting here gives the same answer
    database.execute("DELETE FROM years")
    pipeline.collect_here(database, END)
    assert rows(database) == through_aws
