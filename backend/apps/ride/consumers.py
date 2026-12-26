"""The web socket of the app (ADR-RD-02, docs/API.md "Ride web socket"). One socket per telephone;
whoever is signed in hears about their own trips as a rider and as a driver.

The token comes in the ``Authorization`` header or in the first message, never in the address: an
address is written into the logs of every server on the way."""

import asyncio
import logging
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from rest_framework import serializers as s

from apps.core.exceptions import BusinessRuleError

from . import dispatch, live, positions, tokens, trip_selectors
from . import trip_serializers as ser
from .account_models import RideAccount, RideDriver
from .signals_out import group

log = logging.getLogger(__name__)
AUTH_S = 10  # to say who you are
BEAT_S = 25  # a ping, so that no proxy closes a quiet line
SILENT_S = 80  # three pings without an answer: the telephone is gone
BURST, PER_S = 20, 5  # messages a socket may send at once, and then per second
SIGN_IN, SILENT, TOO_MUCH = 4401, 4408, 4429  # why the server closed

# not the one thread Django's helpers share: a slow query of one must not hold up all the others
_pool = ThreadPoolExecutor(max_workers=16, thread_name_prefix="ride-rt")


async def _run(do: Any, *args: Any, **kw: Any) -> Any:
    return await database_sync_to_async(do, thread_sensitive=False, executor=_pool)(*args, **kw)


class RideConsumer(AsyncJsonWebsocketConsumer):
    account: RideAccount | None = None
    driver_id: Any = None
    until = 0.0
    clock: asyncio.Task[None] | None = None

    async def connect(self) -> None:
        self.heard = self.filled = time.monotonic()
        self.left = float(BURST)
        self.until = time.time() + AUTH_S
        await self.accept()
        self.clock = asyncio.create_task(self._watch())
        header = dict(self.scope["headers"]).get(b"authorization", b"").split()
        if len(header) == 2 and header[0].lower() == b"bearer":
            await self._sign_in(header[1].decode("latin-1"))

    async def disconnect(self, code: int) -> None:
        if self.clock is not None:
            self.clock.cancel()
        if self.account is not None:
            await self.channel_layer.group_discard(group(self.account.pk), self.channel_name)
            await _run(live.socket_gone, self.account.pk)

    async def _watch(self) -> None:
        """The pings, the end of the token, and a telephone that fell silent."""
        beat = time.monotonic()
        while True:
            await asyncio.sleep(1)
            if time.time() >= self.until:
                await self.close(SIGN_IN)
                return
            if time.monotonic() - self.heard > SILENT_S:
                await self.close(SILENT)
                return
            if self.account is not None and time.monotonic() - beat >= BEAT_S:
                beat = time.monotonic()
                try:
                    await self.send_json({"type": "ping"})
                except Exception:  # the telephone has just gone; ``disconnect`` clears up
                    return
                await _run(live.socket_seen, self.account.pk)

    # ------------------------------------------------------------ who it is
    async def _sign_in(self, token: str) -> None:
        try:
            account, until = await _run(tokens.session_of, token)
        except tokens.TokenInvalid:
            await self.close(SIGN_IN)
            return
        if self.account is not None and self.account.pk != account.pk:
            await self.close(SIGN_IN)
            return
        first, self.account, self.until = self.account is None, account, until
        if not first:  # a new token on a line that stays open
            return
        driver = await _run(trip_selectors.driver_of, account)
        self.driver_id = driver.pk if driver else None
        await self.channel_layer.group_add(group(account.pk), self.channel_name)
        await _run(live.socket_seen, account.pk)
        await self._state(0)

    async def _state(self, after: int) -> None:
        account = self.account
        if account is None:
            return

        def read() -> Any:
            return ser.RideActiveSerializer(trip_selectors.now_of(account, after)).data

        await self.send_json({"type": "state", **await _run(read)})

    # ------------------------------------------------------------ from the telephone
    async def receive(self, text_data: Any = None, bytes_data: Any = None, **kw: Any) -> None:
        now = time.monotonic()
        self.left = min(float(BURST), self.left + (now - self.filled) * PER_S) - 1
        self.heard = self.filled = now
        if self.left < 0:
            await self.close(TOO_MUCH)
            return
        try:
            content = await self.decode_json(text_data or "")
        except ValueError:
            content = None
        if not isinstance(content, dict):
            await self._error("BAD_MESSAGE")
            return
        await self.receive_json(content)

    async def receive_json(self, content: Any, **kw: Any) -> None:
        kind = content.get("type")
        if kind == "auth":
            await self._sign_in(str(content.get("token", "")))
            return
        if self.account is None:
            await self.close(SIGN_IN)
            return
        if kind == "pong":
            return
        try:
            if kind == "resume":
                await self._state(s.IntegerField(min_value=0).run_validation(content.get("after")))
            elif kind == "location":
                await self._location(content)
            elif kind in ("offer.accept", "offer.decline"):
                await self._answer(kind, content)
            else:
                await self._error("BAD_MESSAGE")
        except s.ValidationError:
            await self._error("BAD_MESSAGE", kind)
        except BusinessRuleError as exc:
            await self._error(exc.code, kind, exc)

    async def _location(self, content: dict[str, Any]) -> None:
        body = ser.RideLocationSerializer(data=content)
        body.is_valid(raise_exception=True)
        mark = content.get("id") if isinstance(content.get("id"), int) else None
        if self.driver_id is None:
            await self._error("RIDE_LICENCE_FIRST", "location")
            return
        answer = await _run(positions.report, driver_id=self.driver_id, **body.validated_data)
        if answer.problem:
            await self._error(answer.problem, "location", mark=mark)
        elif mark is not None:  # the telephone wants to know that it came
            await self.send_json({"type": "location.ok", "id": mark})

    async def _answer(self, kind: str, content: dict[str, Any]) -> None:
        offer_id = s.UUIDField().run_validation(content.get("offer_id"))
        account = self.account

        def act() -> None:
            driver = trip_selectors.driver_of(account) if account else None
            if driver is None:
                raise BusinessRuleError.from_code("RIDE_LICENCE_FIRST")
            do = dispatch.accept if kind == "offer.accept" else dispatch.decline
            do(driver=driver, offer_id=offer_id)

        await _run(act)  # the news of it comes as ``trip.update``

    async def _error(
        self, code: str, about: Any = "", exc: Any = None, mark: int | None = None
    ) -> None:
        if exc is None and code != "BAD_MESSAGE":
            exc = BusinessRuleError.from_code(code)
        await self.send_json(
            {
                "type": "error",
                "code": code,
                "about": about or "",
                "id": mark,
                "message_bn": getattr(exc, "message_bn", ""),
                "message_en": getattr(exc, "message_en", ""),
            }
        )

    # ------------------------------------------------------------ from the server
    async def ride_message(self, event: dict[str, Any]) -> None:
        kind, body = event["kind"], event["body"]
        if kind == "signed.out":
            await self.close(SIGN_IN)
            return
        if kind == "offer":
            body = await _run(self._offer, body["offer_id"])
        elif kind in ("trip.update", "booking.reminder"):
            body = await _run(self._trip, body["trip_id"])
        if body is not None:
            await self.send_json({"type": kind, **body})

    def _offer(self, offer_id: str) -> dict[str, Any] | None:
        driver = RideDriver.objects.filter(account=self.account).first()
        offer = trip_selectors.open_offer(driver) if driver else None
        if offer is None or str(offer.pk) != offer_id:  # answered meanwhile
            return None
        return {"offer": ser.RideOfferSerializer(offer).data}

    def _trip(self, trip_id: str) -> dict[str, Any] | None:
        trip = trip_selectors.full().filter(pk=trip_id).first()
        if trip is None or self.account is None:
            return None
        if trip.rider_id == self.account.pk:
            return {"role": "RIDER", "trip": ser.RideRiderTripSerializer(trip).data}
        if trip.driver is not None and trip.driver.account_id == self.account.pk:
            return {"role": "DRIVER", "trip": ser.RideDriverTripSerializer(trip).data}
        return None
