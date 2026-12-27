from collections.abc import Iterator
from threading import RLock
from typing import Any

import pytest
from moto import mock_aws
from moto.dynamodb.models import DynamoDBBackend

from app import db
from local import TABLE, create_table


@pytest.fixture(autouse=True)
def one_write_at_a_time(monkeypatch: pytest.MonkeyPatch) -> None:
    # real dynamodb checks and writes in one step, but moto lets two threads pass the same check
    lock = RLock()
    for name in ("put_item", "update_item", "delete_item"):
        write = getattr(DynamoDBBackend, name)

        def locked(*args: Any, write: Any = write, **kwargs: Any) -> Any:
            with lock:
                return write(*args, **kwargs)

        monkeypatch.setattr(DynamoDBBackend, name, locked)


@pytest.fixture(autouse=True)
def fake_dynamodb(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("TABLE_NAME", TABLE)
    monkeypatch.setenv("API_SECRET", "")
    with mock_aws():
        create_table()
        db.table.cache_clear()
        yield
