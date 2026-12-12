"""The generic HTTP reader adapter (X13.4): JSON reads signed with HMAC-SHA256.

Headers: ``X-Reader-Id`` (the reader's code), ``X-Reader-Timestamp`` (Unix seconds) and
``X-Reader-Signature`` (hex). The signature is
``HMAC-SHA256(credential, "<id>.<timestamp>.<sha256 of the body, hex>")``, so a change of the id,
the time or one byte of the body breaks it. A request older (or newer) than the allowed age is
refused. Body::

    {"reads": [{"tid": "...", "epc": "...", "challenge": "<hex>", "response": "<hex>",
                "rssi": -48, "antenna": 1, "time": "2026-12-13T10:00:00+06:00",
                "lat": 23.71, "lon": 90.41}]}

Every field but ``tid`` or ``epc`` is optional. A vendor with its own format adds another adapter
beside this one.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from collections.abc import Mapping
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from .base import RawRead, ReaderAuthError, ReaderPayloadError

ID_HEADER = "X-Reader-Id"
TIME_HEADER = "X-Reader-Timestamp"
SIGNATURE_HEADER = "X-Reader-Signature"


def sign(secret: str, reader_code: str, timestamp: int | str, body: bytes) -> str:
    """The signature a reader sends (used by the simulator and by tests)."""
    message = f"{reader_code}.{timestamp}.{hashlib.sha256(body).hexdigest()}"
    return hmac.new(secret.encode("utf-8"), message.encode("ascii"), hashlib.sha256).hexdigest()


def _header(headers: Mapping[str, str], name: str) -> str:
    wanted = name.lower()
    for key, value in headers.items():
        if key.lower() == wanted:
            return str(value).strip()
    return ""


def _hex(value: Any) -> bytes | None:
    if value in (None, ""):
        return None
    try:
        return bytes.fromhex(str(value))
    except ValueError as exc:
        raise ReaderPayloadError("READER_PAYLOAD_BAD") from exc


def _number(value: Any, *, places: int = 6) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return round(Decimal(str(value)), places)
    except (InvalidOperation, ValueError) as exc:
        raise ReaderPayloadError("READER_PAYLOAD_BAD") from exc


def _int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ReaderPayloadError("READER_PAYLOAD_BAD") from exc


def _time(value: Any) -> datetime | None:
    if value in (None, ""):
        return None
    try:
        if isinstance(value, int | float):
            return datetime.fromtimestamp(float(value), tz=UTC)
        parsed = datetime.fromisoformat(str(value))
    except (TypeError, ValueError, OverflowError, OSError) as exc:
        raise ReaderPayloadError("READER_PAYLOAD_BAD") from exc
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


class GenericHttpAdapter:
    name = "GENERIC_HTTP"

    def authenticate(
        self,
        *,
        reader_code: str,
        secret: str,
        headers: Mapping[str, str],
        body: bytes,
        now: datetime,
        max_age_seconds: int,
    ) -> str:
        stamp = _header(headers, TIME_HEADER)
        given = _header(headers, SIGNATURE_HEADER)
        if not stamp or not given:
            raise ReaderAuthError("READER_SIGNATURE_MISSING")
        expected = sign(secret, reader_code, stamp, body)
        if not hmac.compare_digest(expected, given.lower()):
            raise ReaderAuthError("READER_SIGNATURE_BAD")
        try:
            sent = int(stamp)
        except ValueError as exc:  # signed, but not a time: still not acceptable
            raise ReaderAuthError("READER_TIMESTAMP_OLD") from exc
        if abs(int(now.timestamp()) - sent) > max_age_seconds:
            raise ReaderAuthError("READER_TIMESTAMP_OLD")
        return expected

    def parse(self, body: bytes, *, max_reads: int) -> list[RawRead]:
        try:
            data = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise ReaderPayloadError("READER_PAYLOAD_BAD") from exc
        rows = data.get("reads") if isinstance(data, dict) else None
        if not isinstance(rows, list) or not rows:
            raise ReaderPayloadError("READER_PAYLOAD_BAD")
        if len(rows) > max_reads:
            raise ReaderPayloadError("READER_BATCH_TOO_BIG")
        reads: list[RawRead] = []
        for row in rows:
            if not isinstance(row, dict) or not (row.get("tid") or row.get("epc")):
                raise ReaderPayloadError("READER_PAYLOAD_BAD")
            reads.append(
                RawRead(
                    tid=str(row.get("tid") or "")[:48],
                    epc=str(row.get("epc") or "")[:48],
                    challenge=_hex(row.get("challenge")),
                    response=_hex(row.get("response")),
                    read_at=_time(row.get("time")),
                    rssi=_int(row.get("rssi")),
                    antenna=_int(row.get("antenna")),
                    latitude=_number(row.get("lat")),
                    longitude=_number(row.get("lon")),
                )
            )
        return reads
