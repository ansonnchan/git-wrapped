import json
import os
import time
from collections.abc import Callable
from datetime import date, timedelta
from functools import cache
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.github import GitHubError, UserNotFound
from app.recap import Period

# change this when the saved format changes, so old records are ignored
VERSION = "v1"

HOUR = 60 * 60
DAY = 24 * HOUR

LOCK_SECONDS = 30  # frees the lock if the request holding it crashes
WAIT_SECONDS = 15
POLL_SECONDS = 0.25
PAUSE_SECONDS = 30
NOT_FOUND_SECONDS = 10 * 60


class StillFetching(Exception):
    pass


@cache
def table() -> Any:
    # fail quickly instead of using boto3's 60 second default
    config = Config(connect_timeout=2, read_timeout=2, retries={"mode": "standard", "total_max_attempts": 2})
    return boto3.resource("dynamodb", config=config).Table(os.environ["TABLE_NAME"])


def lifetime(period: Period, today: date) -> int:
    # late contributions can still arrive just after a period ends
    settled = period.finished and today > period.end + timedelta(days=2)
    return 30 * DAY if settled else HOUR


def read(key: str, consistent: bool = False) -> dict[str, Any] | None:
    """The saved record, which may have expired."""
    return table().get_item(Key={"key": key}, ConsistentRead=consistent).get("Item")


def is_fresh(item: dict[str, Any] | None) -> bool:
    # dynamodb can take days to delete old items, so always check
    return item is not None and item["expires_at"] > time.time()


def value_of(item: dict[str, Any]) -> Any:
    value = json.loads(item["value"])
    if value is None:
        raise UserNotFound
    return value


def save(key: str, value: Any, seconds: int) -> None:
    expires_at = int(time.time()) + seconds
    table().put_item(
        Item={
            "key": key,
            "value": json.dumps(value, separators=(",", ":")),
            "expires_at": expires_at,
            # keep it past expiry, in case github is down
            "delete_at": expires_at + 7 * DAY,
        }
    )


def take_lock(key: str) -> bool:
    now = int(time.time())
    expires_at = now + LOCK_SECONDS
    try:
        # dynamodb checks and writes in one step, so only one request can win
        table().put_item(
            Item={"key": f"lock#{key}", "expires_at": expires_at, "delete_at": expires_at},
            ConditionExpression="attribute_not_exists(expires_at) OR expires_at <= :now",
            ExpressionAttributeValues={":now": now},
        )
        return True
    except ClientError as error:
        if error.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise


def release_lock(key: str) -> None:
    table().delete_item(Key={"key": f"lock#{key}"})


def pause(key: str) -> None:
    """Hold the lock for a while after a failure, so nobody retries straight away."""
    expires_at = int(time.time()) + PAUSE_SECONDS
    table().put_item(
        Item={"key": f"lock#{key}", "expires_at": expires_at, "delete_at": expires_at, "failed": True}
    )


def is_paused(key: str) -> bool:
    lock = read(f"lock#{key}")
    return is_fresh(lock) and "failed" in lock


def get_or_fetch(key: str, seconds: int, fetch: Callable[[], Any]) -> Any:
    """Return the saved value, or fetch and save it.

    Only one request fetches at a time. The others get the old value if there is one, or wait.
    """
    key = f"{VERSION}#{key}"
    deadline = time.monotonic() + WAIT_SECONDS
    while True:
        item = read(key)
        if is_fresh(item):
            return value_of(item)
        if take_lock(key):
            break
        if item:
            return value_of(item)
        if is_paused(key):
            raise GitHubError("failed moments ago, not retrying yet")
        if time.monotonic() > deadline:
            raise StillFetching
        time.sleep(POLL_SECONDS)

    # another request may have finished between our read and taking the lock
    item = read(key, consistent=True)
    if is_fresh(item):
        release_lock(key)
        return value_of(item)

    try:
        value = fetch()
    except UserNotFound:
        save(key, None, NOT_FOUND_SECONDS)
        release_lock(key)
        raise
    except Exception as error:
        pause(key)
        if item and isinstance(error, GitHubError):
            print(f"showing old data, GitHub failed: {error}")
            return value_of(item)
        raise
    save(key, value, seconds)
    release_lock(key)
    return value
