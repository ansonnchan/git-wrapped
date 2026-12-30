import os
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import cache
from typing import Any

import boto3
import botocore.session
from botocore.config import Config
from botocore.credentials import AssumeRoleWithWebIdentityCredentialFetcher, DeferredRefreshableCredentials
from botocore.exceptions import BotoCoreError, ClientError

REGION = "us-east-1"
DATABASE_ERRORS = (BotoCoreError, ClientError)

vercel_token = ""  # proves to aws that we are our vercel project. each request brings a fresh one


@cache
def table() -> Any:
    session = botocore.session.get_session()
    # fail quickly instead of using boto3's 60 second default
    retries = {"mode": "standard", "total_max_attempts": 2}
    session.set_default_client_config(Config(connect_timeout=2, read_timeout=2, retries=retries))
    if role := os.environ.get("AWS_ROLE_ARN"):
        # swap the token for temporary access, so there is no permanent aws key to leak
        fetcher = AssumeRoleWithWebIdentityCredentialFetcher(session.create_client, lambda: vercel_token, role)
        session._credentials = DeferredRefreshableCredentials(fetcher.fetch_credentials, "vercel")
    resource = boto3.Session(botocore_session=session, region_name=REGION).resource("dynamodb")
    return resource.Table(os.environ["TABLE_NAME"])


def read(key: str, consistent: bool = False) -> dict[str, Any] | None:
    """The saved record, which may have expired."""
    return table().get_item(Key={"key": key}, ConsistentRead=consistent).get("Item")


def is_fresh(item: dict[str, Any] | None) -> bool:
    # dynamodb can take days to delete old items, so always check
    return item is not None and item["expires_at"] > time.time()


def reason(error: Exception) -> str:
    """What went wrong. For DynamoDB, the code tells too much traffic apart from missing permissions."""
    return error.response["Error"]["Code"] if isinstance(error, ClientError) else str(error) or type(error).__name__


def write_if(write: Callable[..., Any], **details: Any) -> bool:
    """Write only if a condition holds. DynamoDB does both in one step, so only one request can win."""
    try:
        write(**details)
        return True
    except ClientError as error:
        if reason(error) == "ConditionalCheckFailedException":
            return False
        raise


@contextmanager
def carry_on() -> Iterator[None]:
    """For writes that are not worth losing a recap over."""
    try:
        yield
    except DATABASE_ERRORS as error:
        print(f"DynamoDB failed, carrying on: {reason(error)}")
