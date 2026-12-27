import time
from datetime import date

import pytest

from app.cache import DAY, HOUR, get_or_fetch, lifetime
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
