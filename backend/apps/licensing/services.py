"""Writes on the shared licence record (X3.1): issue, suspend, reinstate, cancel, quota.

Every write locks the licence row (``select_for_update``), writes a ``LicenceEvent`` and an audit
row, and remakes the PDF after commit when what it prints changed. Numbers and validity come from
the settings (``numbers``); nothing here is hard-coded. Module flows (X5 to X7) call ``issue``; the
licence applications of X3.2 pass ``source_application``.
"""

from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import audit, events
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.messages import message_pair

from . import numbers, selectors
from .enums import (
    FINAL_STATUSES,
    ORGANISATION_KINDS,
    LicenceEventType,
    LicenceKind,
    LicenceStatus,
)
from .models import Licence, LicenceEvent

ENTITY = "licensing.licence"
SNAPSHOT = (
    "kind",
    "licence_no",
    "holder_person",
    "organisation",
    "subject_type",
    "subject_id",
    "ward",
    "status",
    "status_reason",
    "valid_from",
    "valid_until",
    "quota_total",
    "quota_used",
    "parent",
    "source_application",
)


def _err(code: str, **fmt: Any) -> BusinessRuleError:
    return BusinessRuleError.from_code(code, **fmt)


def _today() -> date:
    return timezone.localdate()


def _reason(reason: str) -> str:
    text = (reason or "").strip()
    if not text:
        raise _err("LICENCE_REASON_REQUIRED")
    return text[:300]


# a closed licence is replaced by another one, whose own notice is sent
TOLD_TO_HOLDER: dict[str, str] = {
    LicenceEventType.SUSPENDED: "licence.suspended",
    LicenceEventType.REINSTATED: "licence.reinstated",
    LicenceEventType.CANCELLED: "licence.cancelled",
}


def _event(
    licence: Licence,
    type_: str,
    *,
    actor: Any,
    reason: str = "",
    data: dict[str, Any] | None = None,
    dedupe_key: str | None = None,
) -> LicenceEvent:
    row = LicenceEvent(
        licence=licence,
        type=type_,
        actor=actor if getattr(actor, "pk", None) else None,
        reason=reason,
        data=data or {},
        at=timezone.now(),
        dedupe_key=dedupe_key,
    )
    row.stamp(actor if getattr(actor, "pk", None) else None)
    row.save()
    return row


def _pdf_after_commit(licence_id: Any) -> None:
    """The PDF is made after the transaction commits (as issuance does)."""
    from . import tasks

    transaction.on_commit(lambda: tasks.make_licence_pdf.delay(str(licence_id)))


def _live_conflict() -> ConflictError:
    bn, en = message_pair("LICENCE_ALREADY_HELD")
    return ConflictError("LICENCE_ALREADY_HELD", bn, en)


def _save_new(licence: Licence) -> None:
    """Insert; the one-live-licence constraints become a 409 instead of a server error."""
    try:
        with transaction.atomic():
            licence.save()
    except IntegrityError as exc:
        text = str(exc)
        if "licensing_one_live" in text:
            raise _live_conflict() from None
        if "licence_no" in text:
            raise ConflictError(
                "LICENCE_NUMBER_TAKEN",
                "এই লাইসেন্স নম্বর ইতিমধ্যে ব্যবহৃত।",
                "This licence number is already used.",
            ) from None
        raise


def _check_holder(kind: str, holder_person: Any, organisation: Any, parent: Any = None) -> None:
    """A person always holds a new licence; the company too for the manufacturer kinds. One
    exception (X5.3, ADR-X43): the model licence of a company whose own licence was recorded from
    the administrator's data and names no person."""
    unnamed = kind == LicenceKind.MODEL and parent is not None and parent.holder_person_id is None
    if (holder_person is None and not unnamed) or (
        kind in ORGANISATION_KINDS and organisation is None
    ):
        raise _err("LICENCE_HOLDER_REQUIRED")


def _subject_fields(subject: Any) -> dict[str, Any]:
    if subject is None:
        return {"subject_type": None, "subject_id": None}
    return {
        "subject_type": ContentType.objects.get_for_model(subject),
        "subject_id": subject.pk,
    }


@transaction.atomic
def issue(
    *,
    actor: Any,
    kind: str,
    holder_person: Any = None,
    organisation: Any = None,
    subject: Any = None,
    ward: Any = None,
    valid_from: date | None = None,
    quota_total: int | None = None,
    parent: Licence | None = None,
    source_application: Any = None,
    request: Any = None,
) -> Licence:
    """Issue a new licence of ``kind``: number and validity from the settings, a QR token, an
    ISSUED event, an audit row; the PDF follows after commit.

    Holder: a person always (REVISION_X §7), and for MANUFACTURER and MODEL the company
    (organisation). A MODEL licence needs a valid parent MANUFACTURER licence of the same
    organisation and a quota of at least 1; its validity follows the parent's."""
    kind = LicenceKind(kind)
    _check_holder(kind, holder_person, organisation, parent)
    start = valid_from or _today()
    until: date | None
    if kind == LicenceKind.MODEL:
        if parent is None or parent.kind != LicenceKind.MANUFACTURER:
            raise _err("LICENCE_KIND_INVALID")
        parent = Licence.objects.select_for_update().get(pk=parent.pk)
        if parent.organisation_id != getattr(organisation, "pk", None):
            raise _err("LICENCE_KIND_INVALID")
        if not selectors.is_valid(parent, on=start):
            raise _err("LICENCE_NOT_VALID")
        if quota_total is None or int(quota_total) < 1:
            raise BusinessRuleError(
                "VALIDATION", "অনুমোদিত সংখ্যা দিন।", "Give the approved number (quota)."
            )
        until = None
    else:
        if parent is not None or quota_total is not None:
            raise _err("LICENCE_KIND_INVALID")
        until = numbers.valid_until(kind, start)
    licence = Licence(
        kind=kind,
        licence_no=numbers.next_licence_no(kind, on=start),
        holder_person=holder_person,
        organisation=organisation,
        ward=ward,
        status=LicenceStatus.ACTIVE,
        issued_at=timezone.now(),
        valid_from=start,
        valid_until=until,
        issued_by=actor if getattr(actor, "pk", None) else None,
        quota_total=int(quota_total) if quota_total is not None else None,
        parent=parent,
        source_application=source_application,
        **_subject_fields(subject),
    )
    licence.stamp(actor)
    _save_new(licence)
    _issue_qr(actor=actor, licence=licence)
    _event(licence, LicenceEventType.ISSUED, actor=actor, data={"licence_no": licence.licence_no})
    audit.record(
        actor=actor,
        action=AuditAction.ISSUE,
        entity=ENTITY,
        entity_id=licence.pk,
        after=audit.snapshot(licence, SNAPSHOT),
        request=request,
    )
    _pdf_after_commit(licence.pk)
    return licence


def _issue_qr(*, actor: Any, licence: Licence) -> None:
    from apps.fleet import qr_services

    qr_services.target_token(actor=actor, target_type="LICENCE", target_id=licence.pk)


def _locked(licence: Licence | Any) -> Licence:
    return Licence.objects.select_for_update().get(pk=getattr(licence, "pk", licence))


def _set_status(
    *,
    actor: Any,
    licence: Licence,
    to: str,
    allowed_from: tuple[str, ...],
    event: str,
    audit_action: str,
    reason: str,
    request: Any = None,
    data: dict[str, Any] | None = None,
    must_be_in_date: bool = False,
) -> Licence:
    with transaction.atomic():
        locked = _locked(licence)
        if locked.status not in allowed_from:
            raise _err("LICENCE_STATUS_INVALID")
        if must_be_in_date and locked.valid_until is not None and locked.valid_until < _today():
            raise _err("LICENCE_NOT_VALID")
        before = audit.snapshot(locked, SNAPSHOT)
        locked.status = to
        locked.status_reason = reason
        locked.status_changed_at = timezone.now()
        locked.stamp(actor)
        locked.save()
        _event(locked, event, actor=actor, reason=reason, data=data)
        if event in TOLD_TO_HOLDER:  # sent after the commit
            events.emit(
                TOLD_TO_HOLDER[event],
                payload={"licence": str(locked.pk), "reason": reason},
                actor=actor,
            )
        audit.record(
            actor=actor,
            action=audit_action,
            entity=ENTITY,
            entity_id=locked.pk,
            before=before,
            after=audit.snapshot(locked, SNAPSHOT),
            request=request,
        )
        _pdf_after_commit(locked.pk)
        _tell_hub(locked)
    return locked


def _tell_hub(licence: Licence) -> None:
    """X10.3 audit: a licence that ends or comes back changes the holder's per-NID count, so the
    national hub is told (a no-op without a hub or a person holder)."""
    from apps.person import nid_limits

    nid_limits.report_later(licence.holder_person_id)


def suspend(*, actor: Any, licence: Licence, reason: str, request: Any = None) -> Licence:
    """ACTIVE → SUSPENDED (permission ``licence.suspend``); a reason is required."""
    return _set_status(
        actor=actor,
        licence=licence,
        to=LicenceStatus.SUSPENDED,
        allowed_from=(LicenceStatus.ACTIVE,),
        event=LicenceEventType.SUSPENDED,
        audit_action=AuditAction.SUSPEND,
        reason=_reason(reason),
        request=request,
    )


def reinstate(*, actor: Any, licence: Licence, reason: str, request: Any = None) -> Licence:
    """SUSPENDED → ACTIVE (permission ``licence.reinstate``). A licence whose last day has passed
    cannot come back (the expiry job makes it EXPIRED)."""
    return _set_status(
        actor=actor,
        licence=licence,
        to=LicenceStatus.ACTIVE,
        allowed_from=(LicenceStatus.SUSPENDED,),
        event=LicenceEventType.REINSTATED,
        audit_action=AuditAction.REINSTATE,
        reason=_reason(reason),
        request=request,
        must_be_in_date=True,
    )


def cancel(*, actor: Any, licence: Licence, reason: str, request: Any = None) -> Licence:
    """ACTIVE, SUSPENDED or EXPIRED → CANCELLED (permission ``licence.cancel``); final."""
    return _set_status(
        actor=actor,
        licence=licence,
        to=LicenceStatus.CANCELLED,
        allowed_from=(LicenceStatus.ACTIVE, LicenceStatus.SUSPENDED, LicenceStatus.EXPIRED),
        event=LicenceEventType.CANCELLED,
        audit_action=AuditAction.CANCEL,
        reason=_reason(reason),
        request=request,
    )


def close(
    *,
    actor: Any,
    licence: Licence,
    reason: str,
    request: Any = None,
    data: dict[str, Any] | None = None,
) -> Licence:
    """ACTIVE → CLOSED; final, but not a cancellation — the licence stays **readable**.

    A licence is closed when another one takes its place (X6.3: the learner permit is closed when
    the driving licence is issued, ADR-X54). The citizen's licence list still shows it, its own PDF
    says "closed", and only the new licence is live.
    """
    return _set_status(
        actor=actor,
        licence=licence,
        to=LicenceStatus.CLOSED,
        allowed_from=(LicenceStatus.ACTIVE,),
        event=LicenceEventType.CLOSED,
        audit_action=AuditAction.UPDATE,
        reason=_reason(reason),
        request=request,
        data=data,
    )


def use_quota(
    *, actor: Any, licence: Licence | Any, count: int = 1, request: Any = None
) -> Licence:
    """Take ``count`` places of a MODEL licence's quota under its row lock (a chassis batch, X5).
    The licence must be valid; when the quota is used up the licence becomes CLOSED."""
    if count < 1:
        raise BusinessRuleError("VALIDATION", "সংখ্যা ১ বা বেশি।", "The count must be 1 or more.")
    with transaction.atomic():
        # parent before child, as ``issue`` locks them: a suspension of the company licence at
        # the same moment cannot slip between the check and the write
        pk: Any = getattr(licence, "pk", licence)
        parent_id = Licence.objects.filter(pk=pk).values_list("parent_id", flat=True).first()
        if parent_id is not None:
            Licence.objects.select_for_update().filter(pk=parent_id).first()
        locked = _locked(licence)
        if locked.kind != LicenceKind.MODEL or locked.quota_total is None:
            raise _err("LICENCE_KIND_INVALID")
        if not selectors.is_valid(locked):
            raise _err("LICENCE_NOT_VALID")
        if locked.quota_used + count > locked.quota_total:
            raise _err("LICENCE_QUOTA_FULL")
        before = audit.snapshot(locked, SNAPSHOT)
        locked.quota_used += count
        _event(
            locked,
            LicenceEventType.QUOTA_USED,
            actor=actor,
            data={"count": count, "used": locked.quota_used, "total": locked.quota_total},
        )
        if locked.quota_used >= locked.quota_total:
            locked.status = LicenceStatus.CLOSED
            locked.status_reason = "quota used"
            locked.status_changed_at = timezone.now()
            _event(locked, LicenceEventType.CLOSED, actor=actor, reason="quota used")
        _pdf_after_commit(locked.pk)  # the PDF prints the number used
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY,
            entity_id=locked.pk,
            before=before,
            after=audit.snapshot(locked, SNAPSHOT),
            request=request,
        )
    return locked


def release_quota(
    *, actor: Any, licence: Licence | Any, count: int = 1, request: Any = None
) -> Licence:
    """Give ``count`` places back to a MODEL licence (X5.4: a draft chassis deleted, its model
    changed, or the chassis rejected). A licence that closed only because its quota was used opens
    again. A licence that is no longer live just gets the count back."""
    if count < 1:
        raise BusinessRuleError("VALIDATION", "সংখ্যা ১ বা বেশি।", "The count must be 1 or more.")
    with transaction.atomic():
        pk: Any = getattr(licence, "pk", licence)
        parent_id = Licence.objects.filter(pk=pk).values_list("parent_id", flat=True).first()
        if parent_id is not None:
            Licence.objects.select_for_update().filter(pk=parent_id).first()
        locked = _locked(licence)
        if locked.kind != LicenceKind.MODEL or locked.quota_total is None:
            raise _err("LICENCE_KIND_INVALID")
        full = locked.status == LicenceStatus.CLOSED and locked.quota_used >= locked.quota_total
        before = audit.snapshot(locked, SNAPSHOT)
        count = min(count, locked.quota_used)
        locked.quota_used -= count
        if full and locked.quota_used < locked.quota_total:
            locked.status = LicenceStatus.ACTIVE
            locked.status_reason = ""
            locked.status_changed_at = timezone.now()
        locked.stamp(actor)
        locked.save()
        _event(
            locked,
            LicenceEventType.QUOTA_FREED,
            actor=actor,
            data={"count": count, "used": locked.quota_used, "total": locked.quota_total},
        )
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY,
            entity_id=locked.pk,
            before=before,
            after=audit.snapshot(locked, SNAPSHOT),
            request=request,
        )
        _pdf_after_commit(locked.pk)
    return locked


def raise_quota(
    *, actor: Any, licence: Licence | Any, count: int, application: Any, request: Any = None
) -> Licence:
    """Add ``count`` places to a MODEL licence (a quota-increase application, X5.3) under its row
    lock. A licence that closed because its quota was used opens again. Once per application. The
    company licence must be valid."""
    if count < 1:
        raise BusinessRuleError("VALIDATION", "সংখ্যা ১ বা বেশি।", "The count must be 1 or more.")
    with transaction.atomic():
        pk: Any = getattr(licence, "pk", licence)
        parent_id = Licence.objects.filter(pk=pk).values_list("parent_id", flat=True).first()
        parent = (
            Licence.objects.select_for_update().filter(pk=parent_id).first() if parent_id else None
        )
        locked = _locked(licence)
        if locked.kind != LicenceKind.MODEL or locked.quota_total is None:
            raise _err("LICENCE_KIND_INVALID")
        key = str(application.pk)
        if locked.events.filter(type=LicenceEventType.QUOTA_RAISED, data__application=key).exists():
            return locked
        if parent is None or not selectors.is_valid(parent):
            raise _err("LICENCE_NOT_VALID")
        full = locked.status == LicenceStatus.CLOSED and locked.quota_used >= locked.quota_total
        if locked.status in FINAL_STATUSES and not full:
            raise _err("LICENCE_STATUS_INVALID")
        before = audit.snapshot(locked, SNAPSHOT)
        locked.quota_total += count
        if full:
            locked.status = LicenceStatus.ACTIVE
            locked.status_reason = ""
            locked.status_changed_at = timezone.now()
        locked.stamp(actor)
        locked.save()
        _event(
            locked,
            LicenceEventType.QUOTA_RAISED,
            actor=actor,
            data={"count": count, "total": locked.quota_total, "application": key},
        )
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY,
            entity_id=locked.pk,
            before=before,
            after=audit.snapshot(locked, SNAPSHOT),
            request=request,
        )
        _pdf_after_commit(locked.pk)
    return locked


# X5.3: what else follows a renewal of a kind (the manufacturer row mirrors its licence)
RenewHook = Callable[[Licence, Any], None]
_renew_hooks: dict[str, RenewHook] = {}


def register_renew_hook(kind: str, hook: RenewHook) -> None:
    _renew_hooks[str(kind)] = hook


def renew(
    *, actor: Any, licence: Licence | Any, application: Any = None, request: Any = None
) -> Licence:
    """Extend a licence by one validity of its kind (X3.2 renewal application): from the day after
    its last day, or from today when it has expired. An expired licence is ACTIVE again, one that
    was suspended stays suspended. Once per application (a repeat returns it unchanged)."""
    with transaction.atomic():
        locked = _locked(licence)
        if locked.kind == LicenceKind.MODEL or locked.status in FINAL_STATUSES:
            raise _err(
                "LICENCE_KIND_INVALID"
                if locked.kind == LicenceKind.MODEL
                else "LICENCE_STATUS_INVALID"
            )
        key = str(getattr(application, "pk", "") or "")
        if (
            key
            and locked.events.filter(type=LicenceEventType.RENEWED, data__application=key).exists()
        ):
            return locked
        today = _today()
        last = locked.valid_until or today
        start = max(last + timedelta(days=1), today)
        before = audit.snapshot(locked, SNAPSHOT)
        locked.valid_until = numbers.valid_until(locked.kind, start)
        if locked.status == LicenceStatus.EXPIRED:
            locked.status = LicenceStatus.SUSPENDED if _held_back(locked) else LicenceStatus.ACTIVE
            locked.status_changed_at = timezone.now()
        locked.stamp(actor)
        # an expired licence whose subject (or company) already holds a newer live licence of
        # its kind cannot come back: the one-live constraints answer 409, not a server error
        # (X10.3 audit, X3.1)
        _save_new(locked)
        _tell_hub(locked)
        _event(
            locked,
            LicenceEventType.RENEWED,
            actor=actor,
            data={"valid_until": str(locked.valid_until), "application": key},
        )
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY,
            entity_id=locked.pk,
            before=before,
            after=audit.snapshot(locked, SNAPSHOT),
            request=request,
        )
        hook = _renew_hooks.get(locked.kind)
        if hook is not None:
            hook(locked, actor)
        _pdf_after_commit(locked.pk)
    return locked


# ------------------------------------------------------------------ the manufacturer licence


def _held_back(licence: Licence) -> bool:
    """SUSPENDED now, or EXPIRED while it was suspended (the expiry event keeps ``previous``)."""
    if licence.status == LicenceStatus.SUSPENDED:
        return True
    if licence.status != LicenceStatus.EXPIRED:
        return False
    last = licence.events.filter(type=LicenceEventType.EXPIRED).order_by("-at").first()
    return bool(last and (last.data or {}).get("previous") == LicenceStatus.SUSPENDED)


def sync_manufacturer_licence(
    *, actor: Any, manufacturer: Any, request: Any = None
) -> Licence | None:
    """Keep the manufacturer's MANUFACTURER licence in step with the number and end date the
    administrator typed on the manufacturer (W4.1 admin page, until X5 issues licences through
    the application). Call inside the transaction that saved the manufacturer (ADR-X31).

    * the same number: the end date is copied (event RENEWED); an expired licence whose new end
      date is today or later becomes ACTIVE again;
    * another number: the old licence is CLOSED and a new one is recorded with the typed number;
    * no licence yet: one is recorded (event ADOPTED), ACTIVE or, when the date has passed,
      EXPIRED.
    """
    number = str(manufacturer.licence_no or "").strip()
    end = manufacturer.licence_valid_to
    if manufacturer.organisation_id is None or not number or end is None:
        return None
    today = _today()
    rows = Licence.objects.select_for_update().filter(
        kind=LicenceKind.MANUFACTURER, organisation_id=manufacturer.organisation_id
    )
    newest = rows.order_by("-issued_at").first()
    if newest is not None and newest.status == LicenceStatus.CANCELLED:
        # a cancelled licence comes back only through the licence pages (``licence.*``
        # permissions), never through the manufacturer page: other edits go on untouched
        return newest
    if newest is not None and newest.status == LicenceStatus.CLOSED and newest.licence_no == number:
        return newest
    current = rows.exclude(status__in=FINAL_STATUSES).order_by("-issued_at").first()
    if current is not None and current.licence_no != number:
        if _held_back(current):
            # a new number never lifts a suspension, also one that has since expired (that needs
            # ``licence.reinstate``)
            raise _err("LICENCE_STATUS_INVALID")
        if Licence.objects.filter(licence_no=number).exists():
            # an old or another company's number: refused before anything is closed
            raise ConflictError(
                "LICENCE_NUMBER_TAKEN",
                "এই লাইসেন্স নম্বর ইতিমধ্যে ব্যবহৃত।",
                "This licence number is already used.",
            )
    if current is not None and current.licence_no == number:
        if current.valid_until == end:
            return current
        before = audit.snapshot(current, SNAPSHOT)
        current.valid_until = end
        current.valid_from = min(current.valid_from, end)
        if current.status == LicenceStatus.EXPIRED and end >= today:
            # back to what it was before it expired: a licence suspended then stays suspended
            current.status = (
                LicenceStatus.SUSPENDED if _held_back(current) else LicenceStatus.ACTIVE
            )
            current.status_changed_at = timezone.now()
        current.stamp(actor)
        current.save()
        _event(
            current,
            LicenceEventType.RENEWED,
            actor=actor,
            data={"valid_until": str(end), "from": "fleet.manufacturer"},
        )
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY,
            entity_id=current.pk,
            before=before,
            after=audit.snapshot(current, SNAPSHOT),
            request=request,
        )
        _pdf_after_commit(current.pk)
        return current
    if current is not None:
        before = audit.snapshot(current, SNAPSHOT)
        current.status = LicenceStatus.CLOSED
        current.status_reason = f"replaced by {number}"[:300]
        current.status_changed_at = timezone.now()
        current.stamp(actor)
        current.save()
        _event(current, LicenceEventType.CLOSED, actor=actor, reason=current.status_reason)
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY,
            entity_id=current.pk,
            before=before,
            after=audit.snapshot(current, SNAPSHOT),
            request=request,
        )
    # the typed licence has only an end date: it started one validity before it (never after
    # today), as a licence issued here would have
    start = min(numbers.valid_from_for(LicenceKind.MANUFACTURER, end), today)
    licence = Licence(
        kind=LicenceKind.MANUFACTURER,
        licence_no=number,
        organisation_id=manufacturer.organisation_id,
        status=LicenceStatus.ACTIVE if end >= today else LicenceStatus.EXPIRED,
        issued_at=timezone.now(),
        valid_from=start,
        valid_until=end,
        issued_by=actor if getattr(actor, "pk", None) else None,
        **_subject_fields(manufacturer),
    )
    licence.stamp(actor)
    _save_new(licence)
    _issue_qr(actor=actor, licence=licence)
    _event(licence, LicenceEventType.ADOPTED, actor=actor, data={"from": "fleet.manufacturer"})
    audit.record(
        actor=actor,
        action=AuditAction.CREATE,
        entity=ENTITY,
        entity_id=licence.pk,
        after=audit.snapshot(licence, SNAPSHOT),
        request=request,
    )
    _pdf_after_commit(licence.pk)
    return licence
