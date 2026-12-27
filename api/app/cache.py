import json
import os
import time
from collections.abc import Callable
from datetime import date, timedelta
from functools import cache
from typing import Any

import boto3

from app.recap import Period

# change this when the saved format changes, so old records are ignored
VERSION = "v1"

HOUR = 60 * 60
DAY = 24 * HOUR


@cache
def table() -> Any:
    return boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])


def lifetime(period: Period, today: date) -> int:
    # late contributions can still arrive just after a period ends
    settled = period.finished and today > period.end + timedelta(days=2)
    return 30 * DAY if settled else HOUR


def get_or_fetch(key: str, seconds: int, fetch: Callable[[], Any]) -> Any:
    """Return the saved value, or fetch and save it. Nothing is saved if fetch raises."""
    key = f"{VERSION}#{key}"
    item = table().get_item(Key={"key": key}).get("Item")
    # dynamodb can take days to delete expired items
    if item and item["expires_at"] > time.time():
        return json.loads(item["value"])

    value = fetch()
    table().put_item(
        Item={
            "key": key,
            "value": json.dumps(value, separators=(",", ":")),
            "expires_at": int(time.time()) + seconds,
        }
    )
    return value
