"""UHF readers and the read ingest (X13.4, ADR-X114).

A reader has **one credential**. The server keeps it encrypted (it recomputes the signature of
every request) and shows it once, when the reader is made or its credential is rotated. A signed
request becomes reads: each is checked by the X13.1 engine (so a read that answered its TAM1
challenge is marked authenticated and one that did not is only identified), stored, resolved to a
plate and registration, and judged by the rules in ``watch``. The reader gets counts back, never
a reason: a stolen or faulty reader learns nothing about a tag.
"""

import hashlib
import re
import secrets
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import audit, pii, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.messages import message_pair
from integrations.readers import RawRead, ReaderAuthError, ReaderPayloadError, get_adapter

from . import verification, watch
from .enums import ReaderKind, ReaderStatus, Reason
from .models import Reader, ReaderBatch, ReaderRead

CODE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{2,39}$")
ENTITY = "tags.reader"


def _error(code: str, status: int = 400) -> BusinessRuleError:
    bn, en = message_pair(code)
    return BusinessRuleError(code, bn, en, status=status)


# ------------------------------------------------------------------ the registry


def _pin(latitude: Any, longitude: Any, *, required: bool) -> tuple[Decimal | None, Decimal | None]:
    if latitude in (None, "") and longitude in (None, ""):
        if required:
            raise BusinessRuleError.from_code("READER_PIN_REQUIRED")
        return None, None
    try:
        lat, lon = Decimal(str(latitude)), Decimal(str(longitude))
    except ArithmeticError, ValueError:
        raise BusinessRuleError.from_code("READER_PIN_INVALID") from None
    if not (Decimal(-90) <= lat <= Decimal(90) and Decimal(-180) <= lon <= Decimal(180)):
        raise BusinessRuleError.from_code("READER_PIN_INVALID")
    return round(lat, 6), round(lon, 6)


def _snapshot(reader: Reader) -> dict[str, Any]:
    """What the audit row holds: never the credential."""
    return {
        "code": reader.code,
        "name": reader.name,
        "kind": reader.kind,
        "adapter": reader.adapter,
        "status": reader.status,
        "organisation": str(reader.organisation_id),
        "police_division": str(reader.police_division_id) if reader.police_division_id else None,
        "ward": str(reader.ward_id) if reader.ward_id else None,
        "latitude": str(reader.latitude) if reader.latitude is not None else None,
        "longitude": str(reader.longitude) if reader.longitude is not None else None,
    }


def _new_secret() -> str:
    return secrets.token_urlsafe(32)


def secret_of(reader: Reader) -> str:
    return pii.decrypt(bytes(reader.secret_enc))


def create_reader(
    *,
    actor: Any,
    code: str,
    name: str,
    kind: str,
    organisation: Any,
    police_division: Any = None,
    ward: Any = None,
    latitude: Any = None,
    longitude: Any = None,
    adapter: str = "GENERIC_HTTP",
    note: str = "",
) -> tuple[Reader, str]:
    """A new reader and its credential (the only time it is shown)."""
    code = (code or "").strip().lower()
    if not CODE_RE.match(code):
        raise BusinessRuleError.from_code("READER_CODE_INVALID")
    if kind not in ReaderKind.values:
        raise BusinessRuleError.from_code("validation_error")
    if get_adapter(adapter) is None:
        raise BusinessRuleError.from_code("validation_error")
    if organisation.kind not in ("DSCC", "POLICE"):
        raise BusinessRuleError.from_code("READER_ORG_INVALID")
    lat, lon = _pin(latitude, longitude, required=kind == ReaderKind.FIXED)
    if police_division is None and ward is not None:
        link = getattr(ward, "police_division_link", None)
        police_division = link.division if link else None
    secret = _new_secret()
    with transaction.atomic():
        if Reader.objects.filter(code=code).exists():
            raise BusinessRuleError.from_code("READER_CODE_TAKEN")
        reader = Reader(
            code=code,
            name=name.strip()[:120],
            kind=kind,
            adapter=adapter,
            organisation=organisation,
            police_division=police_division,
            ward=ward,
            latitude=lat,
            longitude=lon,
            secret_enc=pii.encrypt(secret),
            note=note.strip()[:300],
        )
        reader.stamp(actor)
        reader.save()
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity=ENTITY,
            entity_id=reader.pk,
            after=_snapshot(reader),
        )
    return reader, secret


def rotate_credential(*, actor: Any, reader: Reader) -> tuple[Reader, str]:
    """A new credential; the old one stops working at once."""
    secret = _new_secret()
    with transaction.atomic():
        reader = Reader.objects.select_for_update().get(pk=reader.pk)
        reader.secret_enc = pii.encrypt(secret)
        reader.credential_rotated_at = timezone.now()
        reader.stamp(actor)
        reader.save(
            update_fields=["secret_enc", "credential_rotated_at", "updated_at", "updated_by"]
        )
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY,
            entity_id=reader.pk,
            before=None,
            after={**_snapshot(reader), "credential_rotated": True},
        )
    return reader, secret


def set_status(*, actor: Any, reader: Reader, status: str) -> Reader:
    if status not in ReaderStatus.values:
        raise BusinessRuleError.from_code("validation_error")
    with transaction.atomic():
        reader = Reader.objects.select_for_update().get(pk=reader.pk)
        before = _snapshot(reader)
        reader.status = status
        reader.stamp(actor)
        reader.save(update_fields=["status", "updated_at", "updated_by"])
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY,
            entity_id=reader.pk,
            before=before,
            after=_snapshot(reader),
        )
    return reader


# ------------------------------------------------------------------ authentication


def authenticate(
    *, code: str, headers: Any, body: bytes, now: datetime | None = None
) -> tuple[Reader, Any, str]:
    """The reader behind a signed request, its adapter and the request's signature.

    Every failure but a stale timestamp answers the same way, so a caller learns nothing about
    which readers exist; a stale timestamp is only revealed after the signature has proved the
    caller holds the credential."""
    now = now or timezone.now()
    reader = Reader.objects.filter(code=(code or "").strip().lower()).first()
    adapter = get_adapter(reader.adapter) if reader else None
    if reader is None or adapter is None or reader.status != ReaderStatus.ACTIVE:
        raise _error("READER_AUTH_FAILED", 401)
    try:
        signature = adapter.authenticate(
            reader_code=reader.code,
            secret=secret_of(reader),
            headers=headers,
            body=body,
            now=now,
            max_age_seconds=int(settings_store.get_value("READER_MAX_AGE_SECONDS")),
        )
    except ReaderAuthError as exc:
        if exc.code == "READER_TIMESTAMP_OLD":
            raise _error("READER_TIMESTAMP_OLD", 401) from None
        raise _error("READER_AUTH_FAILED", 401) from None
    return reader, adapter, signature


def enforce_rate(reader: Reader) -> None:
    """At most ``READER_RATE_PER_MINUTE`` requests a minute from one reader."""
    from django.core.cache import cache

    limit = int(settings_store.get_value("READER_RATE_PER_MINUTE"))
    key = f"reader-rate:{reader.pk}:{int(timezone.now().timestamp() // 60)}"
    cache.add(key, 0, timeout=120)
    if cache.incr(key) > limit:
        raise _error("READER_RATE_LIMITED", 429)


def parse(adapter: Any, body: bytes) -> list[RawRead]:
    try:
        return adapter.parse(body, max_reads=int(settings_store.get_value("READER_MAX_BATCH")))
    except ReaderPayloadError as exc:
        raise _error(exc.code, 400) from None


# ------------------------------------------------------------------ ingest


def _when(raw: RawRead, now: datetime) -> datetime:
    """When the tag was read: the reader's clock, never later than now (a reader that is ahead
    must not hide a read in the future)."""
    at = raw.read_at or now
    return min(at, now)


def _is_repeat(reader: Reader, raw: RawRead, at: datetime, window: timedelta) -> bool:
    tid, epc = raw.tid.upper(), raw.epc.upper()
    rows = ReaderRead.objects.filter(
        reader=reader, read_at__gte=at - window, read_at__lte=at + window
    )
    if tid:
        return rows.filter(tid=tid).exists()
    return rows.filter(epc=epc).exists()


def ingest(
    *,
    reader: Reader,
    reads: list[RawRead],
    signature: str,
    now: datetime | None = None,
) -> dict[str, int]:
    """Store, check and judge the reads of one signed request. Counts only come back."""
    now = now or timezone.now()
    debounce = timedelta(seconds=int(settings_store.get_value("READ_DEBOUNCE_SECONDS")))
    with transaction.atomic():
        try:
            with transaction.atomic():
                batch = ReaderBatch.objects.create(
                    reader=reader,
                    signature_hash=hashlib.sha256(signature.encode("ascii")).hexdigest(),
                    received_at=now,
                    read_count=len(reads),
                )
        except IntegrityError:
            raise _error("READER_REPLAYED", 409) from None
        stored: list[tuple[ReaderRead, verification.TagCheck]] = []
        duplicates = 0
        for raw in sorted(reads, key=lambda r: r.read_at or now):
            at = _when(raw, now)
            if _is_repeat(reader, raw, at, debounce):
                duplicates += 1
                continue
            check = verification.verify_uhf(
                verification.UhfRead(
                    tid=raw.tid,
                    epc=raw.epc,
                    challenge=raw.challenge,
                    response=raw.response,
                    reader=reader.code,
                    at=at,
                ),
                actor=None,
                place=reader.code,
            )
            # a replayed challenge proves nothing; a proof that failed later (the tag is blocked)
            # was still given
            authenticated = check.authentic and check.reason != Reason.REPLAY
            row = ReaderRead.objects.create(
                batch=batch,
                reader=reader,
                tag=check.tag,
                tid=raw.tid.upper(),
                epc=raw.epc.upper(),
                read_at=at,
                rssi=raw.rssi,
                antenna=raw.antenna,
                latitude=raw.latitude,
                longitude=raw.longitude,
                authenticated=authenticated,
                outcome=check.outcome,
                reason=check.reason,
                registration=watch.registration_of(check.tag),
            )
            stored.append((row, check))
        hits = watch.evaluate(reader=reader, rows=stored, now=now)
        batch.duplicates = duplicates
        batch.save(update_fields=["duplicates", "updated_at"])
        Reader.objects.filter(pk=reader.pk).update(last_seen_at=now)
    return {"received": len(reads), "stored": len(stored), "duplicates": duplicates, "hits": hits}
