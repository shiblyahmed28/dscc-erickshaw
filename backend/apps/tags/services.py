"""Writes of the tag registry (X13.1): batches, the state of a tag, its binding, and its events.

The checks of a tap or a read are in ``verification``; the supplier's files are in ``supplier``.
Every write here writes an audit row, locks the rows it changes (hard rule 5) and takes an ``actor``
(``None`` for the system, e.g. a clone alarm that blocks a tag).
"""

import hashlib
import re
from dataclasses import dataclass
from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import audit, numbering
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.files import discard_objects, store_generated

from . import keys
from . import supplier as supplier_files
from .enums import (
    NFC_KINDS,
    UHF_KINDS,
    BatchStatus,
    BoundType,
    EventType,
    Source,
    TagKind,
    TagStatus,
)
from .models import Tag, TagBatch, TagEvent

ENTITY_BATCH = "tags.batch"
ENTITY_TAG = "tags.tag"

_NFC_UID = re.compile(r"^[0-9A-F]{14}$")
_UHF_ID = re.compile(r"^[0-9A-F]{24}$")  # a 12-byte TID
_BOUND_FOR_KIND = {
    TagKind.CHASSIS_CHIP: BoundType.CHASSIS,
    TagKind.PLATE_NFC: BoundType.PLATE,
    TagKind.PLATE_UHF: BoundType.PLATE,
    TagKind.BODY_UHF: BoundType.BODY,
}


def normalise_uid(kind: str, uid: Any) -> str:
    """The upper-case hex of an NFC UID (7 bytes) or a UHF TID (8 to 24 bytes), or a refusal."""
    text = re.sub(r"[\s:-]", "", str(uid or "")).upper()
    pattern = _NFC_UID if kind in NFC_KINDS else _UHF_ID
    if not pattern.match(text):
        raise BusinessRuleError.from_code("TAG_UID_INVALID", data={"uid": str(uid or "")[:48]})
    return text


def record_event(
    *,
    tag: Tag | None,
    type: str,
    actor: Any = None,
    source: str = Source.ADMIN,
    uid: str = "",
    **fields: Any,
) -> TagEvent:
    """Append one row to the history (never changed afterwards)."""
    event = TagEvent(
        tag=tag,
        uid=uid or (tag.uid if tag else ""),
        type=type,
        source=source,
        actor=actor if getattr(actor, "pk", None) else None,
        **fields,
    )
    event.stamp(actor)
    event.save()
    return event


# ------------------------------------------------------------------ batches


def _key_check(kind: str, key_id: str) -> None:
    try:
        keyset = keys.get_store().keyset(key_id)
    except keys.TagKeyError as exc:
        raise BusinessRuleError.from_code(
            "TAG_KEYS_NOT_CONFIGURED" if exc.code == "KEYS_NOT_CONFIGURED" else "TAG_KEY_UNKNOWN"
        ) from exc
    if kind in UHF_KINDS and keyset.uhf is None:
        raise BusinessRuleError.from_code("TAG_KEY_UNKNOWN")


def create_batch(
    *,
    actor: Any,
    kind: str,
    supplier: str,
    key_id: str,
    quantity: int | None = None,
    uids: list[str] | None = None,
    note: str = "",
    simulated: bool = False,
) -> TagBatch:
    """Order a batch. ``uids`` (a list of chip UIDs known before encoding) registers them BLANK;
    without it only the count is known and the supplier's manifest names the chips."""
    if kind not in TagKind.values:
        raise BusinessRuleError.from_code("TAG_BATCH_INVALID")
    if not simulated:
        _key_check(kind, key_id)
    clean = [normalise_uid(kind, u) for u in uids or []]
    if len(set(clean)) != len(clean):
        raise BusinessRuleError.from_code("TAG_BATCH_INVALID")
    count = len(clean) if clean else quantity
    if not count or count < 1 or (clean and quantity and quantity != len(clean)):
        raise BusinessRuleError.from_code("TAG_BATCH_INVALID")
    if not supplier.strip():
        raise BusinessRuleError.from_code("TAG_BATCH_INVALID")
    with transaction.atomic():
        if Tag.objects.filter(uid__in=clean).exists():
            raise ConflictError.from_code("TAG_UID_TAKEN")
        year = timezone.localdate().year
        batch = TagBatch(
            batch_no=numbering.next_number(f"TAG-BATCH-{year}", fmt=f"TB-{year}-{{n:04d}}"),
            kind=kind,
            supplier=supplier.strip(),
            key_id=key_id,
            quantity=count,
            simulated=simulated,
            note=note.strip()[:300],
        )
        batch.stamp(actor)
        try:
            batch.save()
            tags = [Tag(batch=batch, kind=kind, uid=u, status=TagStatus.BLANK) for u in clean]
            for tag in tags:
                tag.stamp(actor)
            Tag.objects.bulk_create(tags)
        except IntegrityError as exc:
            raise ConflictError.from_code("TAG_UID_TAKEN") from exc
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity=ENTITY_BATCH,
            entity_id=batch.pk,
            after={"batch_no": batch.batch_no, "kind": kind, "quantity": count, "key_id": key_id},
        )
    return batch


def export_batch(*, actor: Any, batch: TagBatch, host: str) -> bytes:
    """The encrypted encoding file for the supplier. The batch becomes ENCODED; a second export
    gives a new file (a new nonce) for the same batch."""
    stored: list[Any] = []
    try:
        data = _export_batch(actor=actor, batch=batch, host=host, stored=stored)
    except Exception:
        discard_objects(stored)  # the rollback took the row, so the object goes too (G-012)
        raise
    return data


def _export_batch(*, actor: Any, batch: TagBatch, host: str, stored: list[Any]) -> bytes:
    with transaction.atomic():
        locked = TagBatch.objects.select_for_update().get(pk=batch.pk)
        if locked.status not in (BatchStatus.ORDERED, BatchStatus.ENCODED):
            raise BusinessRuleError.from_code("TAG_BATCH_STATE")
        blank = list(locked.tags.filter(status=TagStatus.BLANK).values_list("uid", flat=True))
        data = supplier_files.build_encoding_file(locked, blank_uids=sorted(blank), host=host)
        file = store_generated(
            actor=actor,
            data=data,
            name=f"{locked.batch_no}-encoding.json",
            purpose=FilePurpose.REPORT_EXPORT,
            app="tags",
        )
        stored.append(file)
        before = locked.status
        locked.status = BatchStatus.ENCODED
        locked.export_file = file
        locked.exported_at = timezone.now()
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.EXPORT,
            entity=ENTITY_BATCH,
            entity_id=locked.pk,
            before={"status": before},
            after={"status": locked.status, "sha256": hashlib.sha256(data).hexdigest()},
        )
    return data


@dataclass(frozen=True)
class ImportResult:
    batch: TagBatch
    created: int
    personalised: int
    already: bool  # the same manifest had been imported: nothing changed


def import_manifest(*, actor: Any, batch: TagBatch, data: bytes) -> ImportResult:
    """Take the supplier's manifest: check its signature and that it is this batch's, then register
    the chips PERSONALISED. Importing the same manifest again changes nothing."""
    stored: list[Any] = []
    try:
        return _import_manifest(actor=actor, batch=batch, data=data, stored=stored)
    except Exception:
        discard_objects(stored)  # the rollback took the row, so the object goes too (G-012)
        raise


def _import_manifest(
    *, actor: Any, batch: TagBatch, data: bytes, stored: list[Any]
) -> ImportResult:
    digest = hashlib.sha256(data).hexdigest()
    with transaction.atomic():
        locked = TagBatch.objects.select_for_update().get(pk=batch.pk)
        if locked.status == BatchStatus.RECEIVED and locked.manifest_sha256 == digest:
            return ImportResult(locked, 0, 0, True)
        if locked.status != BatchStatus.ENCODED:
            raise BusinessRuleError.from_code("TAG_BATCH_STATE")
        entries = supplier_files.read_manifest(locked, data)
        existing = {t.uid: t for t in locked.tags.select_for_update().all()}
        blank_set = {u for u, t in existing.items() if t.status == TagStatus.BLANK}
        listed = {e["uid"] for e in entries}
        if blank_set and listed != set(existing):
            raise BusinessRuleError.from_code("TAG_MANIFEST_MISMATCH")
        if Tag.objects.filter(uid__in=listed - set(existing)).exists():
            raise ConflictError.from_code("TAG_UID_TAKEN")
        created = personalised = 0
        file = store_generated(
            actor=actor,
            data=data,
            name=f"{locked.batch_no}-manifest.json",
            purpose=FilePurpose.IMPORT,
            app="tags",
        )
        stored.append(file)
        for entry in entries:
            tag = existing.get(entry["uid"])
            if tag is None:
                tag = Tag(batch=locked, kind=locked.kind, uid=entry["uid"])
                created += 1
            else:
                personalised += 1
            tag.epc = entry.get("epc", "")
            if tag.status == TagStatus.BLANK:  # a blocked or retired chip stays as it is
                tag.status = TagStatus.PERSONALISED
            tag.stamp(actor)
            tag.save()
            record_event(tag=tag, type=EventType.PERSONALISE, actor=actor)
        locked.status = BatchStatus.RECEIVED
        locked.manifest_file = file
        locked.manifest_sha256 = digest
        locked.received_at = timezone.now()
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.IMPORT,
            entity=ENTITY_BATCH,
            entity_id=locked.pk,
            before={"status": BatchStatus.ENCODED},
            after={"status": locked.status, "tags": len(entries), "sha256": digest},
        )
    return ImportResult(locked, created, personalised, False)


def close_batch(*, actor: Any, batch: TagBatch) -> TagBatch:
    with transaction.atomic():
        locked = TagBatch.objects.select_for_update().get(pk=batch.pk)
        if locked.status != BatchStatus.RECEIVED:
            raise BusinessRuleError.from_code("TAG_BATCH_STATE")
        locked.status = BatchStatus.CLOSED
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY_BATCH,
            entity_id=locked.pk,
            before={"status": BatchStatus.RECEIVED},
            after={"status": BatchStatus.CLOSED},
        )
    return locked


# ------------------------------------------------------------------ one tag


def _lock(tag: Tag) -> Tag:
    return Tag.objects.select_for_update().get(pk=tag.pk)


def issue(*, actor: Any, tag: Tag, note: str = "") -> Tag:
    """The chip leaves DSCC's stock (to a manufacturer or the plate maker)."""
    with transaction.atomic():
        locked = _lock(tag)
        if locked.status != TagStatus.PERSONALISED:
            raise BusinessRuleError.from_code("TAG_STATE")
        locked.status = TagStatus.ISSUED
        locked.stamp(actor)
        locked.save()
        record_event(tag=locked, type=EventType.ISSUE, actor=actor, data={"note": note[:200]})
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY_TAG,
            entity_id=locked.pk,
            before={"status": TagStatus.PERSONALISED},
            after={"status": TagStatus.ISSUED},
        )
    return locked


def install(*, actor: Any, tag: Tag, note: str = "") -> Tag:
    """The manufacturer fixed the chip to a chassis (X13.2). The chip is not yet tied to a
    chassis record: ``bind`` does that when the chassis is entered."""
    with transaction.atomic():
        locked = _lock(tag)
        if locked.status != TagStatus.ISSUED or locked.kind != TagKind.CHASSIS_CHIP:
            raise BusinessRuleError.from_code("TAG_STATE")
        locked.status = TagStatus.INSTALLED
        locked.stamp(actor)
        locked.save()
        record_event(tag=locked, type=EventType.INSTALL, actor=actor, data={"note": note[:200]})
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY_TAG,
            entity_id=locked.pk,
            before={"status": TagStatus.ISSUED},
            after={"status": TagStatus.INSTALLED},
        )
    return locked


def bind(*, actor: Any, tag: Tag, bound_type: str, bound_id: Any) -> Tag:
    """Fix the chip to a chassis, a plate or a vehicle body. Once: a bound chip is never moved
    (replace it: block the old one, bind a new one). X13.2 and X13.3 call this."""
    with transaction.atomic():
        locked = _lock(tag)
        if _BOUND_FOR_KIND[TagKind(locked.kind)] != bound_type:
            raise BusinessRuleError.from_code("TAG_STATE")
        if locked.bound_id is not None:
            raise ConflictError.from_code("TAG_ALREADY_BOUND")
        # a chassis chip may already be INSTALLED on its chassis number (X13.2), before the
        # chassis record exists
        allowed: tuple[str, ...] = (TagStatus.PERSONALISED, TagStatus.ISSUED)
        if bound_type == BoundType.CHASSIS:
            allowed = (*allowed, TagStatus.INSTALLED)
        if locked.status not in allowed:
            raise BusinessRuleError.from_code("TAG_STATE")
        before = locked.status
        locked.bound_type = bound_type
        locked.bound_id = bound_id
        locked.bound_at = timezone.now()
        locked.status = TagStatus.INSTALLED if bound_type == BoundType.CHASSIS else TagStatus.BOUND
        locked.stamp(actor)
        try:
            with transaction.atomic():
                locked.save()
        except IntegrityError as exc:  # the object already has a live chip of this kind
            raise ConflictError.from_code("TAG_ALREADY_BOUND") from exc
        record_event(
            tag=locked,
            type=EventType.INSTALL
            if bound_type == BoundType.CHASSIS and before != TagStatus.INSTALLED
            else EventType.BIND,
            actor=actor,
            data={"bound_type": bound_type, "bound_id": str(bound_id)},
        )
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY_TAG,
            entity_id=locked.pk,
            before={"status": before},
            after={"status": locked.status, "bound_type": bound_type, "bound_id": str(bound_id)},
        )
    return locked


def block(*, actor: Any, tag: Tag, reason: str, automatic: bool = False) -> Tag:
    """Stop a tag passing any check. Used by an administrator, and by a clone alarm
    (``automatic``, with the verifying user as ``actor`` or ``None``)."""
    reason = (reason or "").strip()
    if not reason:
        raise BusinessRuleError.from_code("TAG_REASON_REQUIRED")
    with transaction.atomic():
        locked = _lock(tag)
        if locked.status in (TagStatus.BLOCKED, TagStatus.RETIRED):
            if automatic:
                return locked  # already stopped: a second alarm changes nothing
            raise BusinessRuleError.from_code("TAG_STATE")
        before = locked.status
        locked.status_before_block = before
        locked.status = TagStatus.BLOCKED
        locked.stamp(actor)
        locked.save()
        record_event(
            tag=locked,
            type=EventType.BLOCK,
            actor=actor,
            reason=reason[:40] if automatic else "",
            data={"note": reason[:300], "automatic": automatic},
        )
        audit.record(
            actor=actor,
            action=AuditAction.SUSPEND,
            entity=ENTITY_TAG,
            entity_id=locked.pk,
            before={"status": before},
            after={"status": TagStatus.BLOCKED, "reason": reason[:300], "automatic": automatic},
        )
    return locked


def unblock(*, actor: Any, tag: Tag, reason: str) -> Tag:
    reason = (reason or "").strip()
    if not reason:
        raise BusinessRuleError.from_code("TAG_REASON_REQUIRED")
    with transaction.atomic():
        locked = _lock(tag)
        if locked.status != TagStatus.BLOCKED:
            raise BusinessRuleError.from_code("TAG_STATE")
        restored = locked.status_before_block or TagStatus.PERSONALISED
        locked.status = restored
        locked.status_before_block = ""
        locked.stamp(actor)
        try:
            with transaction.atomic():
                locked.save()
        except IntegrityError as exc:  # a replacement was bound while this one was blocked
            raise ConflictError.from_code("TAG_ALREADY_BOUND") from exc
        record_event(tag=locked, type=EventType.UNBLOCK, actor=actor, data={"note": reason[:300]})
        audit.record(
            actor=actor,
            action=AuditAction.REINSTATE,
            entity=ENTITY_TAG,
            entity_id=locked.pk,
            before={"status": TagStatus.BLOCKED},
            after={"status": restored, "reason": reason[:300]},
        )
    return locked
