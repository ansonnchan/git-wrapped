import json
import time
import zlib
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any
from uuid import uuid4

from app import quota
from app.db import DATABASE_ERRORS, carry_on, is_fresh, read, reason, table, write_if
from app.github import GitHubError, GitHubPaused, UserNotFound
from app.limits import TooManyRequests, spend_token
from app.log import count
from app.recap import Period

# change this when the saved format or numbers change, so old records are ignored
VERSION = "v5"

HOUR = 60 * 60
DAY = 24 * HOUR

LOCK_SECONDS = 30  # frees the lock if the request holding it crashes
WAIT_SECONDS = 15
POLL_SECONDS = 1
PAUSE_SECONDS = 30
NOT_FOUND_SECONDS = 10 * 60


class StillFetching(Exception):
    pass


def lifetime(period: Period, today: date) -> int:
    # late contributions can still arrive just after a period ends
    settled = period.finished and today > period.end + timedelta(days=2)
    return 30 * DAY if settled else HOUR


def value_of(item: dict[str, Any]) -> Any:
    value = json.loads(zlib.decompress(item["value"].value))
    if value is None:
        raise UserNotFound
    return value


def save(key: str, value: Any, seconds: int) -> None:
    expires_at = int(time.time()) + seconds
    table().put_item(
        Item={
            "key": key,
            # writes are charged by size, and this makes a recap several times smaller
            "value": zlib.compress(json.dumps(value, separators=(",", ":")).encode()),
            "expires_at": expires_at,
            # keep it past expiry, in case github is down
            "delete_at": expires_at + 7 * DAY,
        }
    )


def take_lock(key: str) -> str | None:
    """A name for this holder, or None if someone else has the lock."""
    now = int(time.time())
    expires_at = now + LOCK_SECONDS
    holder = uuid4().hex
    taken = write_if(
        table().put_item,
        Item={"key": f"lock#{key}", "expires_at": expires_at, "delete_at": expires_at, "holder": holder},
        ConditionExpression="attribute_not_exists(expires_at) OR expires_at <= :now",
        ExpressionAttributeValues={":now": now},
    )
    return holder if taken else None


# a slow request's lock can run out and go to someone else, so both of these check it is still ours
def release_lock(key: str, holder: str) -> None:
    write_if(
        table().delete_item,
        Key={"key": f"lock#{key}"},
        ConditionExpression="holder = :holder",
        ExpressionAttributeValues={":holder": holder},
    )


def pause(key: str, holder: str) -> None:
    """Hold the lock for a while after a failure, so nobody retries straight away."""
    expires_at = int(time.time()) + PAUSE_SECONDS
    write_if(
        table().put_item,
        Item={"key": f"lock#{key}", "expires_at": expires_at, "delete_at": expires_at, "failed": True},
        ConditionExpression="holder = :holder",
        ExpressionAttributeValues={":holder": holder},
    )


def get_or_fetch(key: str, seconds: int, fetch: Callable[[], Any]) -> Any:
    """Return the saved value, or fetch and save it.

    Only one request fetches at a time. The others get the old value if there is one, or wait.
    """
    key = f"{VERSION}#{key}"
    deadline = time.monotonic() + WAIT_SECONDS
    while True:
        item = read(key)
        if is_fresh(item):
            count("cache_hit")
            return value_of(item)
        try:
            # look first, since failing to take a lock costs as much as a write
            lock = read(f"lock#{key}")
            if not is_fresh(lock) and (holder := take_lock(key)):
                break
        except DATABASE_ERRORS as error:
            if not item:
                raise
            print(f"showing old data: {reason(error)}")
            lock = None
        if item:
            count("cache_old")
            return value_of(item)
        if is_fresh(lock) and "failed" in lock:
            raise GitHubError("failed moments ago, not retrying yet")
        if time.monotonic() > deadline:
            raise StillFetching
        time.sleep(POLL_SECONDS)

    # another request may have finished between our read and taking the lock
    with carry_on():
        item = read(key, consistent=True)
    if is_fresh(item):
        count("cache_hit")
        with carry_on():
            release_lock(key, holder)
        return value_of(item)

    count("cache_miss")
    try:
        if quota.is_paused():
            raise GitHubPaused
        spend_token()
        value = fetch()
    except UserNotFound:
        with carry_on():
            save(key, None, NOT_FOUND_SECONDS)
            release_lock(key, holder)
        raise
    except Exception as error:
        with carry_on():
            if isinstance(error, GitHubPaused | TooManyRequests):
                release_lock(key, holder)  # these already stop retries on their own
            else:
                pause(key, holder)
        if item and isinstance(error, (GitHubError, TooManyRequests, *DATABASE_ERRORS)):
            print(f"showing old data: {reason(error)}")
            count("cache_old")
            return value_of(item)
        raise
    # if this fails the lock stays until it runs out, so github is not asked again straight away
    with carry_on():
        save(key, value, seconds)
        release_lock(key, holder)
    return value
