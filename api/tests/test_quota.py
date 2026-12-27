import time

import pytest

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
