import hashlib
import ipaddress
import os
import time
from contextvars import ContextVar

from app.db import database

# each new fetch costs a token, and saved recaps are free
BURST = 30
SECONDS_PER_TOKEN = 60

visitor: ContextVar[str] = ContextVar("visitor", default="unknown")


class TooManyRequests(Exception):
    pass


def visitor_key(ip: str) -> str:
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return "unknown"
    if address.version == 6:
        # one home usually gets a whole /64, so count it as one visitor
        ip = str(ipaddress.ip_network(f"{ip}/64", strict=False))
    # hashed with the secret so addresses are not stored
    return hashlib.sha256(f"{os.environ['API_SECRET']}{ip}".encode()).hexdigest()


# a token bucket stored as one number: the time it will be full again. spending moves that time later, and
# the bucket is empty when it is too far away. redis runs this in one step, so nobody can overspend
SPEND = """
local now, furthest, cost = tonumber(ARGV[1]), tonumber(ARGV[2]), tonumber(ARGV[3])
local full_at = math.max(tonumber(redis.call('GET', KEYS[1]) or 0), now)
if full_at > furthest then return 0 end
full_at = full_at + cost
redis.call('SET', KEYS[1], string.format('%d', full_at), 'EX', string.format('%d', full_at - now))
return 1
"""


def spend_token() -> None:
    now = int(time.time())
    furthest = now + (BURST - 1) * SECONDS_PER_TOKEN
    if not database().eval(SPEND, 1, f"visitor#{visitor.get()}", now, furthest, SECONDS_PER_TOKEN):
        raise TooManyRequests
