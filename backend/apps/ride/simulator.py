"""Telephones for the two development commands ``ride_sim`` and ``ride_load``. Never on a live
server (hard rule 18)."""

import json
from typing import Any

import websockets
from django.conf import settings
from django.core.management.base import CommandError

from . import tokens
from .account_models import RideAccount, RideDevice

URL = "ws://ride-rt:8001/ride/ws/"


def need_dev() -> None:
    if settings.PAYMENT_MODE != "mock" or not settings.DEBUG:
        raise CommandError("Development only: it signs in as other people.")


def sign_in(account: RideAccount, name: str) -> str:
    device, _ = RideDevice.objects.get_or_create(
        account=account, device_id=name, defaults={"platform": "ANDROID"}
    )
    return tokens.open_session(device).access_token


class Phone:
    def __init__(self, token: str) -> None:
        self.token = token
        self.socket: Any = None

    async def open(self) -> dict[str, Any]:
        self.socket = await websockets.connect(
            URL, additional_headers={"Authorization": f"Bearer {self.token}"}, ping_interval=None
        )
        return await self.hear("state")

    async def say(self, kind: str, **body: Any) -> None:
        await self.socket.send(json.dumps({"type": kind, **body}))

    async def next(self) -> dict[str, Any]:
        while True:
            message: dict[str, Any] = json.loads(await self.socket.recv())
            if message["type"] != "ping":
                return message
            await self.say("pong")

    async def hear(self, *kinds: str) -> dict[str, Any]:
        while True:
            message = await self.next()
            if message["type"] in kinds:
                return message

    async def close(self) -> None:
        await self.socket.close()
