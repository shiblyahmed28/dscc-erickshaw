"""The UHF reader contract (X13.4, ADR-X114): how a reader proves who it is and how its request
becomes reads.

Readers differ by vendor. The system only talks to this interface, so a vendor's own format needs
one adapter and nothing else changes (hard rule 10). An adapter checks the request's signature
against the reader's credential and turns the body into ``RawRead`` rows; it never touches the
database and never logs the credential, a signature or a challenge answer.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Protocol


class ReaderAuthError(Exception):
    """The request is not from this reader (a wrong or missing signature, or too old). ``code`` is
    one of ``READER_SIGNATURE_MISSING``, ``READER_SIGNATURE_BAD``, ``READER_TIMESTAMP_OLD``; the
    message never holds a secret or a signature."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class ReaderPayloadError(Exception):
    """The body is not a list of reads the adapter understands (``READER_PAYLOAD_BAD``) or holds
    too many (``READER_BATCH_TOO_BIG``)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class RawRead:
    """One tag seen by a reader, as the reader reported it. ``challenge`` and ``response`` are the
    TAM1 exchange (UCODE DNA); a reader that cannot do it sends neither."""

    tid: str = ""
    epc: str = ""
    challenge: bytes | None = None
    response: bytes | None = None
    read_at: datetime | None = None
    rssi: int | None = None
    antenna: int | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None


class ReaderAdapter(Protocol):
    name: str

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
        """Check the request; return its signature (to refuse the same request twice)."""
        ...

    def parse(self, body: bytes, *, max_reads: int) -> list[RawRead]: ...
