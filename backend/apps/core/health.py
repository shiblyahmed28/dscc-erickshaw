"""Dependency checks for /api/v1/health/ (each bounded by a 2 s timeout)."""

import time
from collections.abc import Callable
from typing import Any

import boto3
import redis
import requests
from botocore.config import Config
from django.conf import settings
from django.db import connection

TIMEOUT = 2
OK, DEGRADED, DOWN = "ok", "degraded", "down"


def check_database() -> None:
    with connection.cursor() as cur:
        cur.execute("SELECT postgis_version()")
        cur.fetchone()


def check_redis() -> None:
    client = redis.Redis.from_url(
        settings.REDIS_URL, socket_connect_timeout=TIMEOUT, socket_timeout=TIMEOUT
    )
    if not client.ping():
        raise RuntimeError("redis ping failed")


def check_s3() -> None:
    client = boto3.client(
        "s3",
        endpoint_url=settings.S3_ENDPOINT,
        aws_access_key_id=settings.S3_ACCESS_KEY,
        aws_secret_access_key=settings.S3_SECRET_KEY,
        config=Config(
            connect_timeout=TIMEOUT,
            read_timeout=TIMEOUT,
            retries={"max_attempts": 1},
            s3={"addressing_style": "path"},
        ),
    )
    client.head_bucket(Bucket=settings.S3_BUCKET)


def check_keycloak() -> None:
    url = f"{settings.KEYCLOAK_URL}/realms/master/.well-known/openid-configuration"
    requests.get(url, timeout=TIMEOUT).raise_for_status()


def check_celery() -> None:
    from config.celery import app

    if not app.control.inspect(timeout=TIMEOUT, limit=1).ping():
        raise RuntimeError("no celery worker answered")


# name -> (check, status when it fails)
CHECKS: dict[str, tuple[Callable[[], None], str]] = {
    "database": (check_database, DOWN),
    "redis": (check_redis, DOWN),
    "s3": (check_s3, DOWN),
    "keycloak": (check_keycloak, DOWN),
    "celery": (check_celery, DEGRADED),
}


def run_checks() -> dict[str, Any]:
    results: dict[str, dict[str, Any]] = {}
    overall = OK
    for name, (fn, failure_status) in CHECKS.items():
        started = time.monotonic()
        try:
            fn()
            status = OK
        except Exception:
            status = failure_status
        results[name] = {"status": status, "ms": int((time.monotonic() - started) * 1000)}
        if status == DOWN:
            overall = DOWN
        elif status == DEGRADED and overall == OK:
            overall = DEGRADED
    return {"status": overall, "checks": results, "version": settings.APP_VERSION}
