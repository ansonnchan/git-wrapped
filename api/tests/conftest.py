import fakeredis
import pytest

from app import db


@pytest.fixture(autouse=True)
def fake_redis(monkeypatch: pytest.MonkeyPatch) -> fakeredis.FakeServer:
    monkeypatch.setenv("API_SECRET", "")
    server = fakeredis.FakeServer()
    monkeypatch.setattr(db.Redis, "from_url", lambda url, **options: fakeredis.FakeRedis(server=server))
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1")
    db.database.cache_clear()
    return server
