import time
from collections.abc import Mapping
from typing import Any

from app.db import is_fresh, read, table, write_if

PAUSE_KEY = "github-pause"
# stop a little early, since several requests can be running at once
RESERVE = 100


def is_paused() -> bool:
    return is_fresh(read(PAUSE_KEY))


def pause(seconds: int) -> None:
    expires_at = int(time.time()) + seconds
    write_if(
        table().put_item,
        Item={"key": PAUSE_KEY, "expires_at": expires_at, "delete_at": expires_at},
        # another request may have been told to wait longer
        ConditionExpression="attribute_not_exists(expires_at) OR expires_at < :new",
        ExpressionAttributeValues={":new": expires_at},
    )


def is_refused(status: int, errors: list[dict[str, Any]]) -> bool:
    """GitHub turned us away, for a rate limit or a bad token."""
    # rate limits can also arrive as a 200 with an error message
    return status in (401, 403, 429) or any(
        error.get("type") == "RATE_LIMITED" or "rate limit" in error.get("message", "").lower() for error in errors
    )


def seconds_to_pause(refused: bool, headers: Mapping[str, str], reserve: int = RESERVE) -> int:
    """How long everyone should stop calling GitHub, or 0 to carry on."""
    seconds = 0
    if refused:
        # github asks for at least a minute when it does not say how long
        seconds = int(headers.get("retry-after", 60))
    if int(headers.get("x-ratelimit-remaining", reserve)) < reserve:
        seconds = max(seconds, int(headers["x-ratelimit-reset"]) - int(time.time()))
    return seconds
