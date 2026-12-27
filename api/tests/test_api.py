from collections.abc import Callable
from datetime import date
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app, get_today
from tests.test_recap import make_collection, make_days

client = TestClient(app)


class FakeGitHub:
    """Stands in for httpx.post and records what was sent."""

    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []
        self.reply: Callable[[dict[str, Any]], httpx.Response] = lambda sent: httpx.Response(500)

    def post(self, url: str, json: dict[str, Any], **kwargs: Any) -> httpx.Response:
        self.sent.append(json)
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


def recap_reply(sent: dict[str, Any]) -> httpx.Response:
    days = {**make_collection(make_days(date(2026, 12, 1), 2, 3)), "contributionYears": [2025, 2026]}
    user = {"databaseId": 1, "login": "Someone", "avatarUrl": "a.png", "current": days, "previous": days}
    return httpx.Response(200, json={"data": {"user": user}})


def test_recap(fake_github: FakeGitHub) -> None:
    fake_github.reply = recap_reply
    body = client.get("/users/someone/recap?year=2026&month=12").json()
    assert body["user"] == {"id": 1, "login": "Someone", "avatar": "a.png"}
    assert body["totals"]["contributions"] == 5
    assert body["years"] == [2026, 2025]
    assert fake_github.sent[0]["variables"] == {
        "login": "someone",
        "from": "2026-12-01T00:00:00Z",
        "to": "2026-12-26T23:59:59Z",
        "previousFrom": "2026-11-01T00:00:00Z",
        "previousTo": "2026-11-26T23:59:59Z",
    }


@pytest.mark.parametrize(("today", "start"), [("2027-01-31", "2026-01-01"), ("2027-02-01", "2027-01-01")])
def test_january_opens_on_last_year(fake_github: FakeGitHub, today: str, start: str) -> None:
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


@pytest.mark.parametrize("response", [httpx.Response(403), httpx.Response(502), httpx.Response(200, text="oops")])
def test_github_failures(fake_github: FakeGitHub, response: httpx.Response) -> None:
    fake_github.reply = lambda sent: response
    assert client.get("/users/someone/recap").status_code == 502


def year_totals_reply(totals: dict[int, int]) -> Callable[[dict[str, Any]], httpx.Response]:
    """An empty recap, then the totals for whichever years are asked about. The join is in 2021."""

    def reply(sent: dict[str, Any]) -> httpx.Response:
        if "contributionYears" in sent["query"]:
            empty = {**make_collection({}), "contributionYears": list(totals)}
            user: dict[str, Any] = {"databaseId": 1, "login": "Someone", "avatarUrl": "a.png"}
            user |= {"current": empty, "previous": empty}
        else:
            user = {
                f"y{year}": {
                    "contributionCalendar": {"totalContributions": total},
                    "joinedGitHubContribution": {"occurredAt": "2021-05-01T00:00:00Z"} if year == 2021 else None,
                }
                for year, total in totals.items()
                if f"y{year}:" in sent["query"]
            }
        return httpx.Response(200, json={"data": {"user": user}})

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
    assert body["years"] == list(totals)
    assert body["nearest_active_year"] == nearest


def test_empty_month_does_not_look_for_other_years(fake_github: FakeGitHub) -> None:
    fake_github.reply = year_totals_reply({2026: 9, 2025: 5})
    assert client.get("/users/someone/recap?year=2026&month=3").json()["nearest_active_year"] is None
    assert len(fake_github.sent) == 1
