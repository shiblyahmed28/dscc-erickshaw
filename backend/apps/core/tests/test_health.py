import pytest

from apps.core import health


@pytest.fixture
def all_ok(monkeypatch):
    for name in ("database", "redis", "s3", "keycloak", "celery"):
        monkeypatch.setitem(health.CHECKS, name, (lambda: None, health.CHECKS[name][1]))


def test_live(api_client):
    resp = api_client.get("/api/v1/health/live/")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_health_all_ok(api_client, all_ok):
    resp = api_client.get("/api/v1/health/")
    body = resp.json()
    assert resp.status_code == 200
    assert body["status"] == "ok"
    assert set(body["checks"]) == {"database", "redis", "s3", "keycloak", "celery"}
    assert all(c["status"] == "ok" for c in body["checks"].values())
    assert "version" in body


def test_health_dependency_down_is_503(api_client, all_ok, monkeypatch):
    def boom():
        raise RuntimeError("redis unreachable")

    monkeypatch.setitem(health.CHECKS, "redis", (boom, health.DOWN))
    resp = api_client.get("/api/v1/health/")
    assert resp.status_code == 503
    assert resp.json()["status"] == "down"
    assert resp.json()["checks"]["redis"]["status"] == "down"


def test_health_celery_missing_is_degraded_200(api_client, all_ok, monkeypatch):
    def no_worker():
        raise RuntimeError("no worker")

    monkeypatch.setitem(health.CHECKS, "celery", (no_worker, health.DEGRADED))
    resp = api_client.get("/api/v1/health/")
    assert resp.status_code == 200
    assert resp.json()["status"] == "degraded"
    assert resp.json()["checks"]["celery"]["status"] == "degraded"


def test_check_database_runs_postgis_query(db):
    health.check_database()


def test_check_redis_and_s3_and_keycloak_and_celery_with_fakes(monkeypatch):
    class FakeRedis:
        def ping(self):
            return True

    monkeypatch.setattr(health.redis.Redis, "from_url", staticmethod(lambda *a, **k: FakeRedis()))
    health.check_redis()

    class FakeS3:
        def head_bucket(self, Bucket):
            assert Bucket

    monkeypatch.setattr(health.boto3, "client", lambda *a, **k: FakeS3())
    health.check_s3()

    class FakeResp:
        def raise_for_status(self):
            return None

    monkeypatch.setattr(health.requests, "get", lambda url, timeout: FakeResp())
    health.check_keycloak()

    class FakeInspect:
        def ping(self):
            return {"celery@w": {"ok": "pong"}}

    from config.celery import app

    monkeypatch.setattr(app.control, "inspect", lambda timeout, limit=None: FakeInspect())
    health.check_celery()
