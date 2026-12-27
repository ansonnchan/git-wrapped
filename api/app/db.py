import os
import time
from functools import cache
from typing import Any

import boto3
from botocore.config import Config


@cache
def table() -> Any:
    # fail quickly instead of using boto3's 60 second default
    config = Config(connect_timeout=2, read_timeout=2, retries={"mode": "standard", "total_max_attempts": 2})
    return boto3.resource("dynamodb", config=config).Table(os.environ["TABLE_NAME"])


def read(key: str, consistent: bool = False) -> dict[str, Any] | None:
    """The saved record, which may have expired."""
    return table().get_item(Key={"key": key}, ConsistentRead=consistent).get("Item")


def is_fresh(item: dict[str, Any] | None) -> bool:
    # dynamodb can take days to delete old items, so always check
    return item is not None and item["expires_at"] > time.time()
