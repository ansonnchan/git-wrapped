import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from app import db, limits
from app.limits import BURST, SECONDS_PER_TOKEN, TooManyRequests, spend_token, visitor_key


def spend_until_refused() -> int:
    for spent in range(BURST * 2):
        try:
            spend_token()
        except TooManyRequests:
            return spent
    raise AssertionError("never refused")


def test_tokens_run_out_and_refill(monkeypatch: pytest.MonkeyPatch) -> None:
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now)
    assert spend_until_refused() == BURST

    monkeypatch.setattr(time, "time", lambda: now + 2 * SECONDS_PER_TOKEN)
    assert spend_until_refused() == 2

    # never saves up more than a full bucket
    monkeypatch.setattr(time, "time", lambda: now + 1000 * SECONDS_PER_TOKEN)
    assert spend_until_refused() == BURST


def test_visitors_have_their_own_tokens() -> None:
    spend_until_refused()
    limits.visitor.set("someone else")
    try:
        spend_token()
    finally:
        limits.visitor.set("unknown")


def test_simultaneous_requests_cannot_overspend(monkeypatch: pytest.MonkeyPatch) -> None:
    now = time.time()
    monkeypatch.setattr(time, "time", lambda: now)
    db.table()

    def spend(_: int) -> bool:
        try:
            spend_token()
            return True
        except TooManyRequests:
            return False

    with ThreadPoolExecutor(20) as pool:
        assert sum(pool.map(spend, range(BURST * 2))) == BURST


def test_visitor_key() -> None:
    assert visitor_key("203.0.113.7") != visitor_key("203.0.113.8")
    assert "203.0.113.7" not in visitor_key("203.0.113.7")
    # same home network, then a different one
    assert visitor_key("2001:db8:1:2::1") == visitor_key("2001:db8:1:2:ffff::9")
    assert visitor_key("2001:db8:1:2::1") != visitor_key("2001:db8:1:3::1")
    assert visitor_key("not an address") == "unknown"
