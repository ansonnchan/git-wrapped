import sqlite3
import time
from typing import Any

import httpx
import pytest

from benchmark import find, github

NEWEST = 1000


class FakeGitHub:
    """Every third account is active, account 7 is too busy to check, and some are not people."""

    def __init__(self) -> None:
        self.replies: list[httpx.Response | Exception] = []  # sent first, before the normal answers
        self.batches: list[list[int]] = []
        self.too_heavy = 1000

    def post(self, url: str, json: dict[str, Any], **kwargs: Any) -> httpx.Response:
        if self.replies:
            reply = self.replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return reply
        variables = json["variables"]
        if "search" in variables:
            # organizations come back empty
            return httpx.Response(200, json={"data": {"search": {"nodes": [{}, {"databaseId": NEWEST}]}}})
        numbers = [self.numbers[node_id] for node_id in variables["ids"]]
        self.batches.append(numbers)
        if len(numbers) > self.too_heavy or 7 in numbers:
            return httpx.Response(200, json={"data": None, "errors": [{"type": "RESOURCE_LIMITS_EXCEEDED"}]})
        nodes = [self.account(number) for number in numbers]
        errors = [{"type": "NOT_FOUND"} for node in nodes if node is None]
        return httpx.Response(200, json={"data": {"nodes": nodes}} | ({"errors": errors} if errors else {}))

    numbers = {github.node_id(number): number for number in range(1, NEWEST + 1)}

    @staticmethod
    def account(number: int) -> dict[str, Any] | None:
        if number % 10 == 0:
            return None
        if number % 10 == 1:
            return {"__typename": "Organization"}
        return person(5 if number % 3 == 0 else 0)


def person(contributions: int, joined: bool = False) -> dict[str, Any]:
    return {
        "__typename": "User",
        "contributionsCollection": {
            "joinedGitHubContribution": {"occurredAt": "2026-03-01T00:00:00Z"} if joined else None,
            "contributionCalendar": {"totalContributions": contributions},
        },
    }


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> FakeGitHub:
    fake = FakeGitHub()
    monkeypatch.setenv("GITHUB_TOKEN", "fake")
    monkeypatch.setattr(httpx, "post", fake.post)
    return fake


@pytest.fixture(autouse=True)
def sleeps(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    slept: list[float] = []
    monkeypatch.setattr(time, "sleep", slept.append)
    return slept


@pytest.fixture
def database() -> sqlite3.Connection:
    return find.open_database(":memory:")


def test_node_id_matches_github() -> None:
    # octocat's account
    assert github.node_id(583231) == "U_kgDOAAjmPw"


def test_joining_github_is_not_being_active() -> None:
    assert find.read_account(5, person(1, joined=True)) == (5, "User", 0)
    assert find.read_account(5, person(3, joined=True)) == (5, "User", 2)
    assert find.read_account(5, person(1)) == (5, "User", 1)


def test_finds_people_and_carries_on_without_repeats(fake: FakeGitHub, database: sqlite3.Connection) -> None:
    find.find(database, 20)
    first = find.count_active(database)
    assert first >= 20
    find.find(database, first + 50)
    assert find.count_active(database) >= first + 50

    rows = database.execute("SELECT id, type, contributions FROM accounts").fetchall()
    assert len(rows) % find.BATCH == 0  # a repeat would have failed to save
    for number, kind, contributions in rows:
        if number == 7:
            assert (kind, contributions) == ("Failed", None)
        else:
            assert (number, kind, contributions) == find.read_account(number, fake.account(number))


def test_does_nothing_once_the_target_is_reached(fake: FakeGitHub, database: sqlite3.Connection) -> None:
    database.execute("INSERT INTO accounts VALUES (3, 'User', 5)")
    find.find(database, 1)
    assert fake.batches == []


def test_splits_a_batch_that_is_too_heavy(fake: FakeGitHub) -> None:
    fake.too_heavy = 2
    accounts = find.check([2, 3, 4, 5, 6])
    assert [account[0] for account in accounts] == [2, 3, 4, 5, 6]
    assert all(kind == "User" for _, kind, _ in accounts)


def test_records_someone_who_always_fails(fake: FakeGitHub, sleeps: list[float]) -> None:
    assert find.check([6, 7]) == [(6, "User", 5), (7, "Failed", None)]
    assert sleeps.count(60) == 1
    assert fake.batches == [[6, 7], [6], [7], [7]]


def test_waits_longer_each_time_github_refuses(fake: FakeGitHub, sleeps: list[float]) -> None:
    fake.replies = [
        httpx.Response(403, headers={"retry-after": "90"}),
        httpx.Response(200, json={"errors": [{"message": "You have exceeded a secondary rate limit"}]}),
        httpx.ConnectError("offline"),
    ]
    assert find.check([3]) == [(3, "User", 5)]
    assert [seconds for seconds in sleeps if seconds > 1] == [90, 120, 60]


def test_stops_when_github_keeps_refusing(fake: FakeGitHub) -> None:
    fake.replies = [httpx.Response(429) for _ in range(github.MAX_REFUSALS)]
    with pytest.raises(github.CrawlStopped):
        find.check([3])
    assert fake.batches == []


def test_stops_on_a_bad_token(fake: FakeGitHub) -> None:
    fake.replies = [httpx.Response(401)]
    with pytest.raises(github.CrawlStopped):
        find.check([3])


def test_leaves_half_the_quota_for_visitors(
    monkeypatch: pytest.MonkeyPatch, fake: FakeGitHub, sleeps: list[float]
) -> None:
    monkeypatch.setattr(time, "time", lambda: 1000)
    answer = {"data": {"nodes": [person(5)]}}
    for remaining in ("2500", "2499"):
        headers = {"x-ratelimit-remaining": remaining, "x-ratelimit-reset": "1600"}
        fake.replies.append(httpx.Response(200, json=answer, headers=headers))
    find.check([3])
    assert 600 not in sleeps
    # the answer is still used, and the wait comes before the next request
    assert find.check([3]) == [(3, "User", 5)]
    assert 600 in sleeps
