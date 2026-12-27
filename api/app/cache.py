import json
import os
import time
from collections.abc import Callable
from datetime import date, timedelta
from functools import cache
from typing import Any

import boto3
from botocore.exceptions import ClientError

from app.recap import Period

# change this when the saved format changes, so old records are ignored
VERSION = "v1"

HOUR = 60 * 60
DAY = 24 * HOUR

LOCK_SECONDS = 30  # frees the lock if the request holding it crashes
WAIT_SECONDS = 15
POLL_SECONDS = 0.25


class StillFetching(Exception):
    pass


@cache
def table() -> Any:
    return boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])


def lifetime(period: Period, today: date) -> int:
    # late contributions can still arrive just after a period ends
    settled = period.finished and today > period.end + timedelta(days=2)
    return 30 * DAY if settled else HOUR


def read(key: str, consistent: bool = False) -> Any:
    item = table().get_item(Key={"key": key}, ConsistentRead=consistent).get("Item")
    # dynamodb can take days to delete expired items
    if item and item["expires_at"] > time.time():
        return json.loads(item["value"])
    return None


def save(key: str, value: Any, seconds: int) -> None:
    text = json.dumps(value, separators=(",", ":"))
    table().put_item(Item={"key": key, "value": text, "expires_at": int(time.time()) + seconds})


def take_lock(key: str) -> bool:
    now = int(time.time())
    try:
        # dynamodb checks and writes in one step, so only one request can win
        table().put_item(
            Item={"key": f"lock#{key}", "expires_at": now + LOCK_SECONDS},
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


def get_or_fetch(key: str, seconds: int, fetch: Callable[[], Any]) -> Any:
    """Return the saved value, or fetch and save it. Nothing is saved if fetch raises.

    If another request is already fetching the same thing, wait for its result.
    """
    key = f"{VERSION}#{key}"
    deadline = time.monotonic() + WAIT_SECONDS
    while True:
        value = read(key)
        if value is not None:
            return value
        if take_lock(key):
            break
        if time.monotonic() > deadline:
            raise StillFetching
        time.sleep(POLL_SECONDS)

    try:
        # another request may have finished between our read and taking the lock
        value = read(key, consistent=True)
        if value is None:
            value = fetch()
            save(key, value, seconds)
        return value
    finally:
        release_lock(key)
