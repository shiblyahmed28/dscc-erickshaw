"""Waking a telephone (spec §7.2, ADR-RD-03): Firebase, only while the app has no open socket.
Off by default; the message holds what to fetch, never a name, a place or a number."""

import json
import logging
from functools import lru_cache
from typing import Any
from uuid import UUID

import jwt
import requests
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from . import live
from .account_models import RideDevice

log = logging.getLogger(__name__)
KINDS = {"offer", "trip.update", "booking.reminder"}
SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 (an address)


def enabled() -> bool:
    return bool(settings.FCM_ENABLED and settings.FCM_CREDENTIALS_FILE)


def wake(account_id: UUID | str, kind: str, body: dict[str, Any]) -> None:
    if kind not in KINDS or not enabled() or live.connected(account_id):
        return
    from .tasks import send_push

    send_push.delay(str(account_id), kind, {k: str(v) for k, v in body.items()})


@lru_cache(maxsize=1)
def _account() -> dict[str, str]:
    with open(settings.FCM_CREDENTIALS_FILE, encoding="utf-8") as f:
        return dict(json.load(f))


def _bearer() -> str:
    known = cache.get("ride:fcm:token")
    if known:
        return str(known)
    who, now = _account(), int(timezone.now().timestamp())
    claim = {
        "iss": who["client_email"], "scope": SCOPE, "aud": TOKEN_URL, "iat": now, "exp": now + 3600,
    }  # fmt: skip
    answer = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
            "assertion": jwt.encode(claim, who["private_key"], algorithm="RS256"),
        },
        timeout=5,
    )
    answer.raise_for_status()
    token = str(answer.json()["access_token"])
    cache.set("ride:fcm:token", token, 3000)
    return token


def deliver(account_id: str, kind: str, body: dict[str, str]) -> int:
    """To every telephone of the account. A telephone that removed the app loses its token."""
    url = f"https://fcm.googleapis.com/v1/projects/{_account()['project_id']}/messages:send"
    sent = 0
    for device in RideDevice.objects.filter(account_id=UUID(account_id)).exclude(push_token=""):
        answer = requests.post(
            url,
            json={
                "message": {
                    "token": device.push_token,
                    "data": {"kind": kind, **body},
                    "android": {"priority": "HIGH", "ttl": "30s"},
                    "apns": {
                        "headers": {"apns-priority": "5", "apns-push-type": "background"},
                        "payload": {"aps": {"content-available": 1}},
                    },
                }
            },
            headers={"Authorization": f"Bearer {_bearer()}"},
            timeout=5,
        )
        if answer.status_code == 404:
            RideDevice.objects.filter(pk=device.pk).update(push_token="")
        elif answer.ok:
            sent += 1
        else:
            log.warning("ride: push refused", extra={"status": answer.status_code})
    return sent
