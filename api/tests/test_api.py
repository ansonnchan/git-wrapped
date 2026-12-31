import json
import threading
import time
import zlib
from collections.abc import Callable
from datetime import date
from typing import Any

import fakeredis
import httpx
import pytest
from fastapi.testclient import TestClient
from redis import ResponseError

from app import cache, db, limits, rankings
from app.main import app, get_today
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


@pytest.mark.parametrize(
    "response",
    [httpx.Response(500), httpx.Response(502), httpx.Response(200, text="oops"), httpx.Response(200, json={"data": None})],
)
def test_github_failures(fake_github: FakeGitHub, response: httpx.Response) -> None:
    fake_github.reply = lambda sent: response
    assert client.get("/users/someone/recap").status_code == 502


def test_repeat_visits_use_the_cache(fake_github: FakeGitHub) -> None:
    fake_github.reply = recap_reply
    first = client.get("/users/someone/recap")
    assert first.status_code == 200
    for name in ("someone", "SomeOne"):
        assert client.get(f"/users/{name}/recap").json() == first.json()
    assert len(fake_github.sent) == 2


def test_counts_different_recaps_and_visitors(fake_github: FakeGitHub) -> None:
    fake_github.reply = recap_reply
    for year, ip in [(2026, "10.0.0.1"), (2026, "10.0.0.1"), (2026, "10.0.0.2"), (2025, "10.0.0.2")]:
        client.get(f"/users/someone/recap?year={year}", headers={"X-Visitor-IP": ip})
    assert (db.database().pfcount("all-recaps"), db.database().pfcount("all-visitors")) == (2, 2)


def test_empty_years_and_failures_are_not_counted(fake_github: FakeGitHub) -> None:
    empty = make_collection(make_days(date(2026, 12, 1), 0))
    fake_github.reply = lambda sent: (
        recap_reply(sent) if "contributionYears" in sent["query"] else user_reply({"current": empty, "previous": empty})
    )
    assert client.get("/users/someone/recap").status_code == 200
    fake_github.reply = lambda sent: httpx.Response(502)
    assert client.get("/users/other/recap").status_code == 502
    assert db.database().pfcount("all-recaps", "all-visitors") == 0


def test_a_visit_we_cannot_count_still_shows_the_recap(
    fake_github: FakeGitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_github.reply = recap_reply
    monkeypatch.setattr(db.database(), "pfadd", refuse)
    assert client.get("/users/someone/recap").status_code == 200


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


def test_database_failure_does_not_reach_github(
    fake_github: FakeGitHub, fake_redis: fakeredis.FakeServer
) -> None:
    fake_redis.connected = False
    assert client.get("/users/someone/recap").status_code == 503
    assert fake_github.sent == []


def refuse(*args: Any, **kwargs: Any) -> None:
    raise ResponseError("max requests limit exceeded")


def test_a_recap_we_cannot_save_is_still_shown(fake_github: FakeGitHub, monkeypatch: pytest.MonkeyPatch) -> None:
    fake_github.reply = recap_reply
    monkeypatch.setattr(cache, "WAIT_SECONDS", 0)
    client.get("/users/someone/recap?year=2025")  # saves who they are
    fake_github.sent.clear()
    monkeypatch.setattr(cache, "save", refuse)
    assert client.get("/users/someone/recap?year=2026").json()["totals"]["contributions"] == 5
    # the next one waits, instead of asking github again straight away
    assert client.get("/users/someone/recap?year=2026").status_code == 503
    assert len(fake_github.sent) == 1


@pytest.mark.parametrize("write", ["set", "eval"])
def test_old_recap_is_shown_when_the_database_refuses_writes(
    fake_github: FakeGitHub, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], write: str
) -> None:
    fake_github.reply = recap_reply
    first = client.get("/users/someone/recap").json()
    fake_github.sent.clear()
    later = time.time() + 2 * cache.HOUR
    monkeypatch.setattr(time, "time", lambda: later)
    monkeypatch.setattr(db.database(), write, refuse)
    assert client.get("/users/someone/recap").json() == first
    assert fake_github.sent == []
    assert "max requests limit exceeded" in capsys.readouterr().out
    assert client.get("/users/new/recap").status_code == 503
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


def test_the_log_says_when_our_token_is_rejected(
    fake_github: FakeGitHub, capsys: pytest.CaptureFixture[str]
) -> None:
    fake_github.reply = lambda sent: httpx.Response(401)
    client.get("/users/someone/recap")
    assert "GITHUB_TOKEN" in capsys.readouterr().out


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
    monkeypatch.setattr(time, "time", lambda: now + 1801)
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


def test_the_weekly_job_uses_the_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("API_SECRET", "right")
    assert client.get("/keep-alive", headers={"Authorization": "Bearer wrong"}).status_code == 403
    assert not db.database().exists("keep-alive")
    assert client.get("/keep-alive", headers={"Authorization": "Bearer right"}).status_code == 200
    assert db.database().exists("keep-alive")


def test_the_secret_cannot_be_empty_online(fake_github: FakeGitHub, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REDIS_URL", "rediss://somewhere.upstash.io")
    with pytest.raises(RuntimeError, match="API_SECRET"):
        client.get("/users/someone/recap")
    assert fake_github.sent == []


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
    redis = db.database()
    items = {key: redis.get(key) for key in redis.keys()}
    saved = str(items) + str([zlib.decompress(item) for key, item in items.items() if key.startswith(b"v")
                              and not key.startswith(b"visitor")])
    assert "Someone" in saved
    assert "enigma" not in saved and "'visitor'" not in saved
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


def test_signed_in_visitors_see_the_public_recap_when_the_database_refuses_writes(
    fake_github: FakeGitHub, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_github.reply = private_reply(fake_github)
    client.get("/users/someone/recap?year=2026")
    monkeypatch.setattr(db.database(), "eval", refuse)
    body = client.get("/users/someone/recap?year=2026", headers=SIGNED_IN).json()
    assert (body["includes_private"], body["private_failed"], body["totals"]["contributions"]) == (False, True, 30)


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
