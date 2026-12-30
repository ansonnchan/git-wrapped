import time

import pytest

from app import quota
from app.db import read
from app.quota import seconds_to_pause


@pytest.mark.parametrize(
    ("refused", "headers", "expected"),
    [
        (False, {}, 0),
        (False, {"x-ratelimit-remaining": "100", "x-ratelimit-reset": "1600"}, 0),
        (False, {"x-ratelimit-remaining": "99", "x-ratelimit-reset": "1600"}, 600),
        (True, {}, 60),
        (True, {"retry-after": "120"}, 120),
        # the longer wait wins
        (True, {"retry-after": "120", "x-ratelimit-remaining": "0", "x-ratelimit-reset": "1600"}, 600),
        (True, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1010"}, 60),
    ],
)
def test_seconds_to_pause(
    monkeypatch: pytest.MonkeyPatch, refused: bool, headers: dict[str, str], expected: int
) -> None:
    monkeypatch.setattr(time, "time", lambda: 1000)
    assert seconds_to_pause(refused, headers) == expected


def test_a_short_pause_does_not_replace_a_longer_one(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(time, "time", lambda: 1000)
    for seconds in (300, 1800, 60):
        quota.pause(seconds)
    assert read(quota.PAUSE_KEY)["expires_at"] == 2800
