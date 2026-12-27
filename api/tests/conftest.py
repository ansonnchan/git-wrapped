from collections.abc import Iterator

import pytest
from moto import mock_aws

from app import cache
from local import TABLE, create_table


@pytest.fixture(autouse=True)
def fake_dynamodb(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.setenv("TABLE_NAME", TABLE)
    with mock_aws():
        create_table()
        cache.table.cache_clear()
        yield
