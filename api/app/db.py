import os
from collections.abc import Iterator
from contextlib import contextmanager
from functools import cache

from redis import Redis, RedisError
from redis.backoff import NoBackoff
from redis.retry import Retry


@cache
def database() -> Redis:
    # fail quickly, but try twice, since an idle connection may have been closed
    return Redis.from_url(
        os.environ["REDIS_URL"], socket_connect_timeout=2, socket_timeout=2, retry=Retry(NoBackoff(), 1)
    )


def reason(error: Exception) -> str:
    return str(error) or type(error).__name__


@contextmanager
def carry_on() -> Iterator[None]:
    """For writes that are not worth losing a recap over."""
    try:
        yield
    except RedisError as error:
        print(f"Redis failed, carrying on: {reason(error)}")
