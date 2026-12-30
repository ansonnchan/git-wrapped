import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from datetime import date
from threading import Barrier

import pytest

from app import cache, db
from app.cache import DAY, HOUR, LOCK_SECONDS, StillFetching, get_or_fetch, lifetime, take_lock
from app.github import GitHubError, UserNotFound
from app.recap import get_period


@pytest.mark.parametrize(
    ("year", "month", "today", "expected"),
    [
        (2026, None, "2026-12-31", HOUR),
        # finished, but late contributions can still arrive
        (2026, None, "2027-01-01", HOUR),
        (2026, None, "2027-01-02", HOUR),
        (2026, None, "2027-01-03", 30 * DAY),
        (2026, 11, "2026-12-26", 30 * DAY),
        (2026, 12, "2026-12-26", HOUR),
    ],
)
def test_lifetime(year: int, month: int | None, today: str, expected: int) -> None:
    day = date.fromisoformat(today)
    assert lifetime(get_period(year, month, day), day) == expected


def test_expired_values_are_fetched_again(monkeypatch: pytest.MonkeyPatch) -> None:
    start = time.time()
    values = iter(["old", "new"])

    def get_at(seconds: int) -> str:
        monkeypatch.setattr(time, "time", lambda: start + seconds)
        return get_or_fetch("key", HOUR, lambda: next(values))

    assert get_at(0) == "old"
    assert get_at(HOUR - 5) == "old"
    assert get_at(HOUR + 5) == "new"


def test_simultaneous_requests_fetch_once() -> None:
    db.table()  # boto3 setup is not thread safe
    fetches = []
    start = Barrier(20)

    def fetch() -> str:
        fetches.append(1)
        time.sleep(0.3)
        return "recap"

    def request() -> str:
        start.wait()
        return get_or_fetch("key", HOUR, fetch)

    with ThreadPoolExecutor(20) as pool:
        results = [future.result() for future in [pool.submit(request) for _ in range(20)]]
    assert results == ["recap"] * 20
    assert len(fetches) == 1


def test_only_one_request_gets_the_lock(monkeypatch: pytest.MonkeyPatch) -> None:
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now)
    assert take_lock("key")
    assert not take_lock("key")
    assert take_lock("other key")

    # the request holding it crashed
    monkeypatch.setattr(time, "time", lambda: now + LOCK_SECONDS)
    assert take_lock("key")


@pytest.mark.parametrize("error", [None, GitHubError("down")])
def test_a_slow_request_leaves_the_next_ones_lock_alone(
    monkeypatch: pytest.MonkeyPatch, error: Exception | None
) -> None:
    clock = Clock(monkeypatch)

    def slow() -> str:
        clock.now += LOCK_SECONDS
        assert take_lock(f"{cache.VERSION}#key")  # ours ran out
        if error:
            raise error
        return "slow"

    with pytest.raises(GitHubError) if error else nullcontext():
        get_or_fetch("key", HOUR, slow)
    clock.now += LOCK_SECONDS - 1
    assert not take_lock(f"{cache.VERSION}#key")


def test_value_saved_just_before_taking_the_lock_is_used(monkeypatch: pytest.MonkeyPatch) -> None:
    real_take_lock = cache.take_lock

    def someone_finishes_first(key: str) -> bool:
        cache.save(key, "theirs", HOUR)
        return real_take_lock(key)

    monkeypatch.setattr(cache, "take_lock", someone_finishes_first)
    assert get_or_fetch("key", HOUR, lambda: "ours") == "theirs"


class Clock:
    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self.now = time.time()
        monkeypatch.setattr(time, "time", lambda: self.now)


def fail() -> str:
    raise GitHubError("down")


def never() -> str:
    raise AssertionError("should not fetch")


def test_failure_pauses_before_retrying(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = Clock(monkeypatch)
    with pytest.raises(GitHubError, match="down"):
        get_or_fetch("key", HOUR, fail)
    with pytest.raises(GitHubError, match="not retrying"):
        get_or_fetch("key", HOUR, never)
    clock.now += cache.PAUSE_SECONDS
    assert get_or_fetch("key", HOUR, lambda: "worked") == "worked"


def test_failure_shows_the_old_value(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = Clock(monkeypatch)
    get_or_fetch("key", HOUR, lambda: "old")
    clock.now += HOUR
    assert get_or_fetch("key", HOUR, fail) == "old"
    assert get_or_fetch("key", HOUR, never) == "old"
    clock.now += cache.PAUSE_SECONDS
    assert get_or_fetch("key", HOUR, lambda: "new") == "new"


def test_old_value_is_shown_while_another_request_fetches(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = Clock(monkeypatch)
    get_or_fetch("key", HOUR, lambda: "old")
    clock.now += HOUR
    assert take_lock(f"{cache.VERSION}#key")
    assert get_or_fetch("key", HOUR, never) == "old"


def test_our_own_bugs_also_pause() -> None:
    # otherwise every visitor would repeat the same failing fetch
    with pytest.raises(ZeroDivisionError):
        get_or_fetch("key", HOUR, lambda: 1 / 0)
    with pytest.raises(GitHubError):
        get_or_fetch("key", HOUR, never)


def test_unknown_users_are_remembered_for_a_while(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = Clock(monkeypatch)

    def missing() -> str:
        raise UserNotFound

    for fetch in (missing, never):
        with pytest.raises(UserNotFound):
            get_or_fetch("key", HOUR, fetch)
    clock.now += cache.NOT_FOUND_SECONDS
    assert get_or_fetch("key", HOUR, lambda: "just joined") == "just joined"


def test_deleted_account_replaces_the_old_value(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = Clock(monkeypatch)
    get_or_fetch("key", HOUR, lambda: "old")
    clock.now += HOUR

    def missing() -> str:
        raise UserNotFound

    for fetch in (missing, never):
        with pytest.raises(UserNotFound):
            get_or_fetch("key", HOUR, fetch)


def test_waiting_gives_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cache, "WAIT_SECONDS", 0)
    monkeypatch.setattr(cache, "POLL_SECONDS", 0)
    assert take_lock(f"{cache.VERSION}#key")
    with pytest.raises(StillFetching):
        get_or_fetch("key", HOUR, lambda: "never")
