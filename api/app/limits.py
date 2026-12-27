import hashlib
import ipaddress
import os
import time
from contextvars import ContextVar

from botocore.exceptions import ClientError

from app.db import table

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


def spend_token() -> None:
    """A token bucket stored as one number: the time it will be full again.

    Spending a token moves that time later. The bucket is empty when it is too far away.
    """
    now = int(time.time())
    furthest = now + (BURST - 1) * SECONDS_PER_TOKEN
    # both updates check and write in one step, so simultaneous requests cannot overspend
    was_full = update(
        "SET full_at = :new, delete_at = :new",
        "attribute_not_exists(full_at) OR full_at <= :now",
        {":new": now + SECONDS_PER_TOKEN, ":now": now},
    )
    if not was_full and not update(
        "SET full_at = full_at + :cost, delete_at = full_at + :cost",
        "full_at <= :furthest",
        {":cost": SECONDS_PER_TOKEN, ":furthest": furthest},
    ):
        raise TooManyRequests


def update(expression: str, condition: str, values: dict[str, int]) -> bool:
    try:
        table().update_item(
            Key={"key": f"visitor#{visitor.get()}"},
            UpdateExpression=expression,
            ConditionExpression=condition,
            ExpressionAttributeValues=values,
        )
        return True
    except ClientError as error:
        if error.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise
