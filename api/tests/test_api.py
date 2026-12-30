import json
import threading
import time
from collections.abc import Callable
from datetime import date
from typing import Any

import boto3
import httpx
import pytest
from fastapi.testclient import TestClient
from moto.sts.models import STSBackend

from app import cache, db, limits, rankings
from app.main import app, get_today
from local import TABLE
from tests.test_recap import make_collection, make_days

client = TestClient(app)


class FakeGitHub:
    """Stands in for httpx.post and records what was sent."""

    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []
        self.tokens: list[str] = []
        self.time_zones: list[str | None] = []
        self.current = threading.local()  # two requests can run at once
        self.reply: Callable[[dict[str, Any]], httpx.Response] = lambda sent: httpx.Response(500)

    def post(self, url: str, json: dict[str, Any], **kwargs: Any) -> httpx.Response:
        self.sent.append(json)
        self.current.token = kwargs["headers"]["Authorization"].removeprefix("Bearer ")
        self.tokens.append(self.current.token)
        self.time_zones.append(kwargs["headers"].get("Time-Zone"))
        response = self.reply(json)
        response.request = httpx.Request("POST", url)
        return response


@pytest.fixture
def fake_github(monkeypatch: pytest.MonkeyPatch) -> FakeGitHub:
    fake = FakeGitHub()
    monkeypatch.setenv("GITHUB_TOKEN", "fake")
    monkeypatch.setattr(httpx, "post", fake.post)
    set_today("2026-12-26")
    return fake


def set_today(day: str) -> None:
    app.dependency_overrides[get_today] = lambda: date.fromisoformat(day)


def user_reply(user: dict[str, Any]) -> httpx.Response:
    return httpx.Response(200, json={"data": {"user": user}})


def recap_reply(sent: dict[str, Any], years: tuple[int, ...] = (2025, 2026)) -> httpx.Response:
    if "contributionYears" in sent["query"]:
        found = {"id": "U_1", "login": "Someone", "avatarUrl": "a.png"}
        return user_reply({**found, "contributionsCollection": {"contributionYears": list(years)}})
    days = make_collection(make_days(date(2026, 12, 1), 2, 3))
    return user_reply({"current": days, "previous": days})


def test_recap(fake_github: FakeGitHub) -> None:
    fake_github.reply = recap_reply
    body = client.get("/users/someone/recap?year=2026&month=12").json()
    assert body["user"] == {"id": "U_1", "login": "Someone", "avatar": "a.png", "years": [2026, 2025]}
    assert body["totals"]["contributions"] == 5
    assert fake_github.sent[1]["variables"] == {
        "id": "U_1",
        "from": "2026-12-01T00:00:00Z",
        "to": "2026-12-26T23:59:59Z",
        "previousFrom": "2026-11-01T00:00:00Z",
        "previousTo": "2026-11-26T23:59:59Z",
    }
    assert set(fake_github.time_zones) == {"UTC"}


@pytest.mark.parametrize(("today", "start"), [("2027-11-30", "2026-01-01"), ("2027-12-01", "2027-01-01")])
def test_a_new_year_opens_in_december(fake_github: FakeGitHub, today: str, start: str) -> None:
    fake_github.reply = recap_reply
    set_today(today)
    assert client.get("/users/someone/recap").json()["start"] == start


@pytest.mark.parametrize(
    "path", ["/users/bad_name!/recap", "/users/someone/recap?year=2030", "/users/someone/recap?year=2026&month=13"]
)
def test_bad_requests_never_reach_github(fake_github: FakeGitHub, path: str) -> None:
    assert client.get(path).status_code in (400, 422)
    assert fake_github.sent == []


def test_unknown_user(fake_github: FakeGitHub) -> None:
    fake_github.reply = lambda sent: httpx.Response(
        200, json={"data": {"user": None}, "errors": [{"type": "NOT_FOUND"}]}
    )
    assert client.get("/users/nobody/recap").status_code == 404


def test_partial_data_is_a_failure(fake_github: FakeGitHub) -> None:
    def partial(sent: dict[str, Any]) -> httpx.Response:
        body = recap_reply(sent).json()
        return httpx.Response(200, json={**body, "errors": [{"type": "RESOURCE_LIMITS_EXCEEDED"}]})

    fake_github.reply = partial
    assert client.get("/users/someone/recap").status_code == 502


@pytest.mark.parametrize("response", [httpx.Response(500), httpx.Response(502), httpx.Response(200, text="oops")])
def test_github_failures(fake_github: FakeGitHub, response: httpx.Response) -> None:
    fake_github.reply = lambda sent: response
    assert client.get("/users/someone/recap").status_code == 502


def year_totals_reply(totals: dict[int, int]) -> Callable[[dict[str, Any]], httpx.Response]:
    """An empty recap, then the totals for whichever years are asked about. The join is in 2021."""

    def reply(sent: dict[str, Any]) -> httpx.Response:
        if "contributionYears" in sent["query"]:
            return recap_reply(sent, tuple(totals))
        if "previous:" in sent["query"]:
            return user_reply({"current": make_collection({}), "previous": make_collection({})})
        return user_reply(
            {
                f"y{year}": {
                    "contributionCalendar": {"totalContributions": total},
                    "joinedGitHubContribution": {"occurredAt": "2021-05-01T00:00:00Z"} if year == 2021 else None,
                }
                for year, total in totals.items()
                if f"y{year}:" in sent["query"]
            }
        )

    return reply


@pytest.mark.parametrize(
    ("totals", "year", "nearest"),
    [
        ({2026: 9, 2025: 0, 2024: 5}, 2025, 2026),  # a tie goes to the newer year
        ({2026: 9, 2025: 0, 2024: 0, 2023: 0, 2022: 3}, 2023, 2022),
        ({2026: 0, 2021: 1}, 2026, None),  # 2021 is only the join
        ({2026: 0}, 2026, None),
    ],
)
def test_empty_year_points_to_the_nearest_active_one(
    fake_github: FakeGitHub, totals: dict[int, int], year: int, nearest: int | None
) -> None:
    fake_github.reply = year_totals_reply(totals)
    body = client.get(f"/users/someone/recap?year={year}").json()
    assert body["user"]["years"] == list(totals)
    assert body["nearest_active_year"] == nearest


def test_empty_month_does_not_look_for_other_years(fake_github: FakeGitHub) -> None:
    fake_github.reply = year_totals_reply({2026: 9, 2025: 5})
    assert client.get("/users/someone/recap?year=2026&month=3").json()["nearest_active_year"] is None
    assert len(fake_github.sent) == 2  # the user, then the recap


def activity_reply(sent: dict[str, Any]) -> httpx.Response:
    if "contributionYears" in sent["query"]:
        return recap_reply(sent)
    none = {"totalCount": 0, "nodes": []}
    return user_reply(
        {
            "starredRepositories": {"pageInfo": {"hasNextPage": False}, "edges": []},
            "contributionsCollection": {"pullRequestContributions": none, "pullRequestReviewContributions": none},
        }
    )


@pytest.mark.parametrize(("route", "reply"), [("recap", recap_reply), ("activity", activity_reply)])
def test_repeat_visits_use_the_cache(
    fake_github: FakeGitHub, route: str, reply: Callable[[dict[str, Any]], httpx.Response]
) -> None:
    fake_github.reply = reply
    first = client.get(f"/users/someone/{route}")
    assert first.status_code == 200
    for name in ("someone", "SomeOne"):
        assert client.get(f"/users/{name}/{route}").json() == first.json()
    assert len(fake_github.sent) == 2


def test_january_and_the_whole_year_are_cached_separately(fake_github: FakeGitHub) -> None:
    fake_github.reply = recap_reply
    year = client.get("/users/someone/recap?year=2026").json()
    january = client.get("/users/someone/recap?year=2026&month=1").json()
    assert (year["end"], january["end"]) == ("2026-12-26", "2026-01-31")
    # only years have a personality
    assert (year["personality"], january["personality"]) == ({"name": "ghost", "value": 5}, None)


def test_failures_are_not_cached(fake_github: FakeGitHub, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_github.reply = lambda sent: (
        recap_reply(sent) if "contributionYears" in sent["query"] else httpx.Response(502)
    )
    assert client.get("/users/someone/recap").status_code == 502
    fake_github.reply = recap_reply
    later = time.time() + cache.PAUSE_SECONDS
    monkeypatch.setattr(time, "time", lambda: later)
    assert client.get("/users/someone/recap").status_code == 200


def test_database_failure_does_not_reach_github(fake_github: FakeGitHub) -> None:
    boto3.client("dynamodb").delete_table(TableName=TABLE)
    assert client.get("/users/someone/recap").status_code == 503
    assert fake_github.sent == []


def test_slow_fetch_elsewhere_asks_to_try_again(
    fake_github: FakeGitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(cache, "WAIT_SECONDS", 0)
    cache.take_lock(f"{cache.VERSION}#user#someone")
    response = client.get("/users/someone/recap")
    assert response.status_code == 503
    assert response.headers["Retry-After"] == "5"
    assert fake_github.sent == []


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(429),
        httpx.Response(403, headers={"Retry-After": "120"}),
        httpx.Response(401),
        # github can also send limits as a normal looking response
        httpx.Response(200, json={"data": None, "errors": [{"message": "You have exceeded a secondary rate limit."}]}),
    ],
)
def test_rate_limit_pauses_everyone(fake_github: FakeGitHub, response: httpx.Response) -> None:
    fake_github.reply = recap_reply
    saved = client.get("/users/saved/recap").json()
    fake_github.sent.clear()

    fake_github.reply = lambda sent: response
    for name in ("one", "two", "three"):
        assert client.get(f"/users/{name}/recap").status_code == 503
    assert len(fake_github.sent) == 1
    assert client.get("/users/saved/recap").json() == saved


def test_low_allowance_finishes_then_pauses(fake_github: FakeGitHub, monkeypatch: pytest.MonkeyPatch) -> None:
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now)
    headers = {"X-RateLimit-Remaining": "99", "X-RateLimit-Reset": str(int(now) + 1800)}

    def reply(sent: dict[str, Any]) -> httpx.Response:
        response = recap_reply(sent)
        if "previous:" in sent["query"]:
            response.headers.update(headers)
        return response

    fake_github.reply = reply
    assert client.get("/users/someone/recap").status_code == 200
    assert client.get("/users/other/recap").status_code == 503

    fake_github.reply = recap_reply
    monkeypatch.setattr(time, "time", lambda: now + 1800)
    assert client.get("/users/other/recap").status_code == 200


def test_old_recap_is_shown_while_paused(fake_github: FakeGitHub, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_github.reply = recap_reply
    first = client.get("/users/someone/recap").json()
    later = time.time() + 2 * cache.HOUR
    monkeypatch.setattr(time, "time", lambda: later)
    fake_github.reply = lambda sent: httpx.Response(429)
    assert client.get("/users/someone/recap").json() == first


def test_greedy_visitor_is_limited_but_others_are_not(
    fake_github: FakeGitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(limits, "BURST", 2)
    fake_github.reply = recap_reply
    greedy, other = {"X-Visitor-IP": "203.0.113.7"}, {"X-Visitor-IP": "203.0.113.8"}
    assert client.get("/users/someone/recap", headers=greedy).status_code == 200
    refused = client.get("/users/new/recap", headers=greedy)
    assert (refused.status_code, refused.headers["Retry-After"]) == (429, "60")
    # saved recaps are free
    assert client.get("/users/someone/recap", headers=greedy).status_code == 200
    assert client.get("/users/new/recap", headers=other).status_code == 200


def test_only_our_website_can_call_the_api(fake_github: FakeGitHub, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_SECRET", "right")
    fake_github.reply = recap_reply
    for headers in ({}, {"X-API-Secret": "wrong"}):
        assert client.get("/users/someone/recap", headers=headers).status_code == 403
    assert fake_github.sent == []
    assert client.get("/users/someone/recap", headers={"X-API-Secret": "right"}).status_code == 200


def test_log_line_has_no_username(fake_github: FakeGitHub, capsys: pytest.CaptureFixture[str]) -> None:
    fake_github.reply = recap_reply
    client.get("/users/someone/recap")
    client.get("/users/someone/recap")
    output = capsys.readouterr().out
    first, second = [json.loads(line) for line in output.splitlines()]
    assert "someone" not in output
    assert first["route"] == "/users/{username}/recap"
    assert (first["cache_miss"], first["github_calls"]) == (2, 2)
    assert (second["cache_hit"], "github_calls" in second) == (2, False)


def test_on_vercel_the_database_needs_its_token(fake_github: FakeGitHub, monkeypatch: pytest.MonkeyPatch) -> None:
    role = "arn:aws:iam::123456789012:role/git-wrapped-api"
    monkeypatch.setenv("AWS_ROLE_ARN", role)
    monkeypatch.setenv("API_SECRET", "right")
    fake_github.reply = recap_reply
    db.table.cache_clear()
    swapped: list[tuple[str, str]] = []
    swap = STSBackend.assume_role_with_web_identity

    def spy(self: STSBackend, **kwargs: Any) -> Any:
        swapped.append((kwargs["role_arn"], db.vercel_token))
        return swap(self, **kwargs)

    monkeypatch.setattr(STSBackend, "assume_role_with_web_identity", spy)
    url = "/users/someone/recap?year=2026"
    # a stranger's token is never looked at
    assert client.get(url, headers={"X-Vercel-OIDC-Token": "stranger"}).status_code == 403
    assert client.get(url, headers={"X-API-Secret": "right"}).status_code == 503
    assert fake_github.sent == [] and swapped == []

    headers = {"X-API-Secret": "right", "X-Vercel-OIDC-Token": "from-vercel"}
    assert client.get(url, headers=headers).status_code == 200
    assert client.get(url, headers=headers).status_code == 200
    assert swapped == [(role, "from-vercel")]  # the access is reused until it runs out


SIGNED_IN = {"X-GitHub-Token": "visitor"}


def private_reply(fake: FakeGitHub, own: bool = True) -> Callable[[dict[str, Any]], httpx.Response]:
    """30 public contributions, or 100 with the visitor's own token."""

    def reply(sent: dict[str, Any]) -> httpx.Response:
        if fake.current.token == "fake":
            if "contributionYears" in sent["query"]:
                return recap_reply(sent)
            days = make_collection(make_days(date(2026, 1, 1), 10, 0, 10, 0, 10))
        else:
            days = make_collection(make_days(date(2026, 1, 1), 20, 20, 20, 20, 20))
        return user_reply({"isViewer": own, "current": days, "previous": days})

    return reply


def test_signing_in_adds_private_work_without_saving_it(fake_github: FakeGitHub) -> None:
    fake_github.reply = private_reply(fake_github)
    mine = client.get("/users/someone/recap?year=2026", headers=SIGNED_IN).json()
    assert mine["includes_private"] is True
    assert (mine["totals"]["contributions"], mine["totals"]["private"]) == (100, 70)
    assert mine["personality"] == {"name": "enigma", "value": 70}
    assert sorted(fake_github.tokens) == ["fake", "fake", "visitor"]

    # everyone else still gets the public one, and nothing about the visit is in the database
    others = client.get("/users/someone/recap?year=2026").json()
    assert others["includes_private"] is False
    assert (others["totals"]["contributions"], others["totals"]["private"]) == (30, 0)
    items = str(boto3.resource("dynamodb").Table(TABLE).scan()["Items"])
    assert "enigma" not in items and "'visitor'" not in items
    assert len(fake_github.sent) == 3

    # it is fetched again every time
    client.get("/users/someone/recap?year=2026", headers=SIGNED_IN)
    assert fake_github.tokens[3:] == ["visitor"]


def test_signing_in_ranks_public_work_only(fake_github: FakeGitHub, monkeypatch: pytest.MonkeyPatch) -> None:
    # 30 public contributions beat 60%. their 100 with private work would beat 99%
    needed = {"contributions": range(20, 70), "active_days": range(1, 51), "longest_streak": range(1, 51)}
    monkeypatch.setattr(rankings, "load", lambda: {"pull_requests": range(50, 100), "days": [needed]})
    fake_github.reply = private_reply(fake_github)
    mine = client.get("/users/someone/recap?year=2026", headers=SIGNED_IN).json()
    assert mine["totals"]["contributions"] == 100
    assert mine["rankings"] == {"contributions": 60, "active_days": 52, "longest_streak": 50}


def test_someone_elses_recap_stays_public(fake_github: FakeGitHub) -> None:
    fake_github.reply = private_reply(fake_github, own=False)
    body = client.get("/users/someone/recap?year=2026", headers=SIGNED_IN).json()
    assert (body["includes_private"], body["totals"]["contributions"]) == (False, 30)


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(403, json={"message": "no"}),
        httpx.Response(429, json={"message": "no"}),
        httpx.Response(500),
        httpx.Response(200, json={"data": {"user": None}}),
        httpx.Response(200, json={"data": {"user": {}}, "errors": [{"type": "FORBIDDEN"}]}),
    ],
)
def test_without_the_private_part_the_public_recap_still_shows(
    fake_github: FakeGitHub, response: httpx.Response
) -> None:
    public = private_reply(fake_github)
    fake_github.reply = lambda sent: public(sent) if fake_github.current.token == "fake" else response
    body = client.get("/users/someone/recap?year=2026", headers=SIGNED_IN).json()
    assert (body["includes_private"], body["private_failed"], body["totals"]["contributions"]) == (False, True, 30)
    # a pause would stop this new recap
    assert client.get("/users/other/recap?year=2026").status_code == 200


def test_a_cancelled_token_asks_them_to_sign_in_again(fake_github: FakeGitHub) -> None:
    public = private_reply(fake_github)
    fake_github.reply = lambda sent: public(sent) if fake_github.current.token == "fake" else httpx.Response(401)
    assert client.get("/users/someone/recap?year=2026", headers=SIGNED_IN).status_code == 401
    assert client.get("/users/other/recap?year=2026").status_code == 200


def test_refreshing_too_often_shows_the_public_recap(fake_github: FakeGitHub) -> None:
    fake_github.reply = private_reply(fake_github)
    replies = [client.get("/users/someone/recap?year=2026", headers=SIGNED_IN) for _ in range(limits.BURST + 1)]
    assert {reply.status_code for reply in replies} == {200}
    assert replies[0].json()["includes_private"] is True
    assert replies[-1].json()["private_failed"] is True


def test_a_visitors_low_quota_does_not_pause_everyone(fake_github: FakeGitHub) -> None:
    public = private_reply(fake_github)

    def reply(sent: dict[str, Any]) -> httpx.Response:
        response = public(sent)
        if fake_github.current.token == "visitor":
            response.headers.update({"x-ratelimit-remaining": "1", "x-ratelimit-reset": str(int(time.time()) + 600)})
        return response

    fake_github.reply = reply
    assert client.get("/users/someone/recap?year=2026", headers=SIGNED_IN).json()["includes_private"] is True
    assert client.get("/users/other/recap?year=2026").status_code == 200


def test_public_and_private_are_fetched_at_the_same_time(fake_github: FakeGitHub) -> None:
    both = threading.Barrier(2, timeout=5)  # fails unless two requests are waiting together
    answer = private_reply(fake_github)

    def reply(sent: dict[str, Any]) -> httpx.Response:
        if "contributionYears" not in sent["query"]:
            both.wait()
        return answer(sent)

    fake_github.reply = reply
    body = client.get("/users/someone/recap?year=2026", headers=SIGNED_IN).json()
    assert (body["includes_private"], body["totals"]["private"]) == (True, 70)
