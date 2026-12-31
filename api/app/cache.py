import json
import time
import zlib
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any
from uuid import uuid4

from redis import RedisError

from app import quota
from app.db import carry_on, database, reason
from app.github import GitHubError, GitHubPaused, UserNotFound
from app.limits import TooManyRequests, spend_token
from app.log import count
from app.recap import Period

# change this when the saved format or numbers change, so old records are ignored
VERSION = "v6"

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


def read(key: str) -> dict[str, Any] | None:
    """The saved record, which may have expired."""
    saved = database().get(key)
    return json.loads(zlib.decompress(saved)) if saved else None


def is_fresh(item: dict[str, Any] | None) -> bool:
    return item is not None and item["expires_at"] > time.time()


def value_of(item: dict[str, Any]) -> Any:
    if item["value"] is None:
        raise UserNotFound
    return item["value"]


def save(key: str, value: Any, seconds: int) -> None:
    item = {"value": value, "expires_at": int(time.time()) + seconds}
    # compressed, so the free database fits several times more. kept past expiry, in case github is down
    database().set(key, zlib.compress(json.dumps(item, separators=(",", ":")).encode()), ex=seconds + 7 * DAY)


def take_lock(key: str) -> str | None:
    """A name for this holder, or None if someone else has the lock."""
    holder = uuid4().hex
    # redis checks and writes in one step, so only one request can win
    return holder if database().set(f"lock#{key}", holder, nx=True, ex=LOCK_SECONDS) else None


# a slow request's lock can run out and go to someone else, so both of these check it is still ours
def release_lock(key: str, holder: str) -> None:
    script = "if redis.call('GET', KEYS[1]) == ARGV[1] then redis.call('DEL', KEYS[1]) end"
    database().eval(script, 1, f"lock#{key}", holder)


def pause(key: str, holder: str) -> None:
    """Hold the lock for a while after a failure, so nobody retries straight away."""
    script = "if redis.call('GET', KEYS[1]) == ARGV[1] then redis.call('SET', KEYS[1], 'failed', 'EX', ARGV[2]) end"
    database().eval(script, 1, f"lock#{key}", holder, PAUSE_SECONDS)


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
            if holder := take_lock(key):
                break
        except RedisError as error:
            if not item:
                raise
            print(f"showing old data: {reason(error)}")
        if item:
            count("cache_old")
            return value_of(item)
        if database().get(f"lock#{key}") == b"failed":
            raise GitHubError("failed moments ago, not retrying yet")
        if time.monotonic() > deadline:
            raise StillFetching
        time.sleep(POLL_SECONDS)

    # another request may have finished between our read and taking the lock
    with carry_on():
        item = read(key)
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
        if item and isinstance(error, (GitHubError, TooManyRequests, RedisError)):
            print(f"showing old data: {reason(error)}")
            count("cache_old")
            return value_of(item)
        raise
    # if this fails the lock stays until it runs out, so github is not asked again straight away
    with carry_on():
        save(key, value, seconds)
        release_lock(key, holder)
    return value
