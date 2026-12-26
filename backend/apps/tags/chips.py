"""X13.2: the chassis chips of the manufacturers — allocation, hand-over, install, replacement.

DSCC allocates chips from its stock to one manufacturer within one MODEL licence's quota (the X5.2
quota: ``licensing.Licence.quota_total``). Each line is one chip and one chassis number, assigned by
DSCC from the pattern setting (``CHASSIS_NUMBER_ASSIGNED_BY_DSCC``) or left for the manufacturer to
give when it installs the chip. The allocation is handed over by DSCC and signed for by the
manufacturer; only then can chips be installed. The first tap of an installed chip is verified (the
same check as any other, ``verification.verify_nfc``). A chip is tied to its chassis record when
the chassis is entered (``attach``). Lock order: allocation → tag (chips) and licence
→ allocation (quota)."""

import re
from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import audit, events, numbering, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import File
from apps.fleet import quota
from apps.fleet.models import ApprovedModel, ChassisMaster, Manufacturer, Vehicle
from apps.fleet.services import normalise_serial
from apps.licensing.models import Licence

from . import keys, services, verification
from .enums import (
    AllocationStatus,
    BoundType,
    Flag,
    Outcome,
    Reason,
    ReplacementStatus,
    TagKind,
    TagStatus,
    TamperState,
)
from .models import ChipAllocation, ChipAllocationLine, ChipReplacement, Tag

ENTITY_ALLOCATION = "tags.allocation"
ENTITY_LINE = "tags.allocation_line"
ENTITY_REPLACEMENT = "tags.replacement"
_TOKEN = re.compile(r"\{(MFR|MODEL|YYYY|SEQ:([3-9]))\}")


def _err(code: str, **fmt: Any) -> BusinessRuleError:
    return BusinessRuleError.from_code(code, **fmt)


# ------------------------------------------------------------------ chassis numbers


def _alnum(text: str, length: int, fallback: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(text).upper())[:length] or fallback


def numbers_by_dscc() -> bool:
    return bool(settings_store.get_value("CHASSIS_NUMBER_ASSIGNED_BY_DSCC"))


def number_in_use(chassis_no: str) -> bool:
    """A chassis number nobody may be given: it is a chassis record, a vehicle, or a chip's."""
    return (
        ChassisMaster.objects.filter(chassis_no=chassis_no).exists()
        or Vehicle.objects.filter(chassis_no=chassis_no).exists()
        or ChipAllocationLine.objects.filter(chassis_no=chassis_no).exists()
    )


def next_chassis_no(maker: Manufacturer, model: ApprovedModel, *, year: int) -> str:
    """The next chassis number from ``CHASSIS_NUMBER_PATTERN``, skipping one already in use. Call
    inside ``transaction.atomic()`` (the counter row is locked). A pattern with ``{YYYY}`` counts
    from 1 every year."""
    pattern = str(settings_store.get_value("CHASSIS_NUMBER_PATTERN"))
    series = f"CHNO-{model.pk}" + (f"-{year}" if "{YYYY}" in pattern else "")  # <= 64
    # the whole code: a licence number cut short is the same for every company (X18 B-112)
    mfr = _alnum(maker.code or maker.name_en, 16, "MFR")
    mod = _alnum(model.model_name, 12, "MODEL")
    for _ in range(1000):
        value = numbering.next_value(series)

        def token(match: re.Match[str], value: int = value) -> str:
            name = match.group(1)
            if name == "MFR":
                return mfr
            if name == "MODEL":
                return mod
            if name == "YYYY":
                return f"{year:04d}"
            return f"{value:0{int(match.group(2))}d}"

        number = normalise_serial(_TOKEN.sub(token, pattern))
        if not number_in_use(number):
            return number
    raise _err("SEQUENCE_ERROR")


# ------------------------------------------------------------------ allocation


def allocated(licence_id: Any) -> int:
    """Chips already allocated against one model licence's quota."""
    from django.db.models import Sum

    total = ChipAllocation.objects.filter(licence_id=licence_id).aggregate(n=Sum("quantity"))["n"]
    return int(total or 0)


def allocatable(licence: Licence) -> int:
    return max((licence.quota_total or 0) - allocated(licence.pk), 0)


def stock(*, lock: bool = False) -> Any:
    """Personalised, unbound chassis chips nobody has been given yet. A simulated chip is stock
    only while the simulator is on."""
    qs = Tag.objects.filter(
        kind=TagKind.CHASSIS_CHIP,
        status=TagStatus.PERSONALISED,
        bound_id__isnull=True,
        allocation_line__isnull=True,
    )
    if not keys.simulator_enabled():
        qs = qs.filter(batch__simulated=False)
    qs = qs.order_by("created_at", "uid")
    return qs.select_for_update(skip_locked=True, of=("self",)) if lock else qs


def create_allocation(
    *, actor: Any, maker: Manufacturer, model: ApprovedModel, quantity: int, note: str = ""
) -> ChipAllocation:
    """Give ``quantity`` chips from stock to ``maker`` for ``model`` within its quota."""
    if quantity < 1:
        raise _err("validation")
    with transaction.atomic():
        found = quota.model_licence(maker, model)
        if found is None or not quota.usable(found):
            raise _err("CHIP_ALLOCATION_NO_LICENCE")
        licence = Licence.objects.select_for_update().get(pk=found.pk)  # licence → allocation
        left = allocatable(licence)
        if quantity > left:
            raise _err("CHIP_ALLOCATION_OVER_QUOTA", left=left, wanted=quantity)
        chips = list(stock(lock=True)[:quantity])
        if len(chips) < quantity:
            raise _err("CHIP_ALLOCATION_NO_STOCK", have=len(chips), wanted=quantity)
        today = timezone.localdate()
        by_dscc = numbers_by_dscc()
        allocation = ChipAllocation(
            allocation_no=numbering.chip_allocation_no(today.year),
            manufacturer=maker,
            approved_model=model,
            licence_id=licence.pk,
            quantity=quantity,
            numbers_by_dscc=by_dscc,
            note=note.strip()[:300],
        )
        allocation.stamp(actor)
        allocation.save()
        for chip in chips:
            line = ChipAllocationLine(
                allocation=allocation,
                tag=chip,
                chassis_no=next_chassis_no(maker, model, year=today.year) if by_dscc else "",
            )
            line.stamp(actor)
            line.save()
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity=ENTITY_ALLOCATION,
            entity_id=allocation.pk,
            after={
                "allocation_no": allocation.allocation_no,
                "manufacturer": str(maker.pk),
                "model": model.model_name,
                "quantity": quantity,
                "numbers_by_dscc": by_dscc,
            },
        )
        _render_pdf(allocation, actor)
    return allocation


def _lock_allocation(allocation: ChipAllocation) -> ChipAllocation:
    return ChipAllocation.objects.select_for_update().get(pk=allocation.pk)


def hand_over(*, actor: Any, allocation: ChipAllocation) -> ChipAllocation:
    """DSCC gives the chips to the manufacturer: they leave stock (``ISSUED``)."""
    with transaction.atomic():
        locked = _lock_allocation(allocation)
        if locked.status != AllocationStatus.PREPARED:
            raise _err("CHIP_ALLOCATION_STATE")
        for line in locked.lines.select_related("tag").order_by("created_at"):
            services.issue(actor=actor, tag=line.tag, note=locked.allocation_no)
        locked.status = AllocationStatus.HANDED_OVER
        locked.handed_over_by = actor
        locked.handed_over_at = timezone.now()
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY_ALLOCATION,
            entity_id=locked.pk,
            before={"status": AllocationStatus.PREPARED},
            after={"status": AllocationStatus.HANDED_OVER},
        )
        _render_pdf(locked, actor)
    return locked


def receive(*, actor: Any, maker: Manufacturer, allocation: ChipAllocation) -> ChipAllocation:
    """The manufacturer signs for the chips (the second signature of the hand-over record)."""
    with transaction.atomic():
        locked = _lock_allocation(allocation)
        if locked.manufacturer_id != maker.pk:
            raise _err("CHIP_NOT_FOUND")
        if locked.status != AllocationStatus.HANDED_OVER:
            raise _err("CHIP_ALLOCATION_STATE")
        locked.status = AllocationStatus.RECEIVED
        locked.received_by = actor
        locked.received_at = timezone.now()
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY_ALLOCATION,
            entity_id=locked.pk,
            before={"status": AllocationStatus.HANDED_OVER},
            after={"status": AllocationStatus.RECEIVED},
        )
        _render_pdf(locked, actor)
    return locked


def _render_pdf(allocation: ChipAllocation, actor: Any) -> None:
    """The allocation sheet (chip UID, chassis number, a QR per row) and, once handed over, the
    two signatures of the hand-over record. The sheet is a copy; the rows are the record."""
    from . import allocation_pdf

    allocation.pdf_file = allocation_pdf.render(allocation, actor=actor)
    allocation.save(update_fields=["pdf_file", "updated_at"])


# ------------------------------------------------------------------ install


def _own_file(actor: Any, file_id: Any) -> File:
    """A picture the manufacturer's own organisation uploaded."""
    file = File.objects.filter(pk=file_id).select_related("created_by").first() if file_id else None
    if file is None:
        raise _err("CHIP_PHOTO_REQUIRED")
    owner = file.created_by
    mine = getattr(actor, "organisation_id", None)
    if owner is None or (
        owner.pk != getattr(actor, "pk", None) and (mine is None or owner.organisation_id != mine)
    ):
        raise _err("PHOTO_FILE_INVALID")
    if not str(file.mime_type or "").startswith("image/"):
        raise _err("PHOTO_FILE_INVALID")  # a picture, not a document
    return file


def install(
    *,
    actor: Any,
    maker: Manufacturer,
    url: str,
    chassis_no: str = "",
    photo_id: Any = None,
) -> ChipAllocationLine:
    """Tap a chip onto a chassis: the first tap is checked like any other, the chip must be one
    of this manufacturer's received allocation, and it is installed once. A chassis record that
    already exists for the number gets the chip at once; otherwise it gets it when it is entered."""
    photo = _own_file(actor, photo_id)
    check = verification.verify_nfc(url, actor=actor, place="chip install")
    tag = check.tag
    if tag is None or tag.kind != TagKind.CHASSIS_CHIP:
        raise _err("CHIP_NOT_FOUND")
    with transaction.atomic():
        line = (
            ChipAllocationLine.objects.select_for_update(of=("self",))
            .select_related("allocation")
            .filter(tag=tag, allocation__manufacturer=maker)
            .first()
        )
        if line is None:
            raise _err("CHIP_NOT_FOUND")  # neutral: another maker's chip looks the same
        if line.allocation.status != AllocationStatus.RECEIVED:
            raise _err("CHIP_NOT_RECEIVED")
        if line.installed_at is not None:
            raise ConflictError.from_code("CHIP_ALREADY_INSTALLED")
        if check.reason == Reason.REPLAY:
            raise _err("CHIP_TAP_USED")  # the chip is fine: a mistake in the form used the tap
        if check.outcome != Outcome.PASS:
            raise _err("CHIP_INSTALL_CHECK_FAILED")
        given = normalise_serial(chassis_no) if chassis_no else ""
        if line.chassis_no:
            if given and given != line.chassis_no:
                raise _err("CHIP_CHASSIS_NO_MISMATCH")
        else:
            if not given:
                raise _err("CHIP_CHASSIS_NO_REQUIRED")
            if (
                Vehicle.objects.filter(chassis_no=given).exists()
                or ChipAllocationLine.objects.filter(chassis_no=given).exists()
                or ChassisMaster.objects.filter(chassis_no=given)
                .exclude(manufacturer=maker)
                .exists()
            ):
                raise ConflictError.from_code("CHIP_CHASSIS_NO_TAKEN")
            line.chassis_no = given
        if (
            line.chassis_no
            and ChassisMaster.objects.filter(chassis_no=line.chassis_no)
            .exclude(manufacturer=maker)
            .exists()
        ):  # a number DSCC gave, already entered by another maker
            raise ConflictError.from_code("CHIP_CHASSIS_NO_TAKEN")
        entered = (
            ChassisMaster.objects.filter(chassis_no=line.chassis_no, manufacturer=maker).first()
            if line.chassis_no
            else None
        )
        wanted = line.allocation.approved_model_id
        if (
            entered is not None
            and wanted
            and entered.approved_model_id
            and entered.approved_model_id != wanted
        ):
            # a chip counted against one model's quota is not fixed to another model's chassis
            raise _err("CHIP_MODEL_MISMATCH")
        services.install(actor=actor, tag=tag, note=line.allocation.allocation_no)
        line.installed_at = timezone.now()
        line.installed_by = actor
        line.install_photo = photo
        line.stamp(actor)
        try:
            with transaction.atomic():
                line.save()
        except IntegrityError as exc:  # another line took the number
            raise ConflictError.from_code("CHIP_CHASSIS_NO_TAKEN") from exc
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY_LINE,
            entity_id=line.pk,
            after={"installed": True, "chassis_no": line.chassis_no, "tag": tag.uid},
        )
        master = ChassisMaster.objects.filter(
            chassis_no=line.chassis_no, manufacturer=maker
        ).first()
        if master is not None:
            _bind(actor, line, master)
    return line


def _bind(actor: Any, line: ChipAllocationLine, chassis: ChassisMaster) -> None:
    tag = Tag.objects.get(pk=line.tag_id)
    if tag.bound_id is None:
        services.bind(actor=actor, tag=tag, bound_type=BoundType.CHASSIS, bound_id=chassis.pk)


# ------------------------------------------------------------------ replacement


def request_replacement(
    *, actor: Any, maker: Manufacturer, line_id: Any, reason: str
) -> ChipReplacement:
    reason = (reason or "").strip()[:300]
    if not reason:
        raise _err("CHIP_REASON_REQUIRED")
    with transaction.atomic():
        line = (
            ChipAllocationLine.objects.select_for_update(of=("self",))
            .select_related("allocation", "tag")
            .filter(pk=line_id, allocation__manufacturer=maker)
            .first()
        )
        if line is None or line.allocation.status != AllocationStatus.RECEIVED:
            raise _err("CHIP_NOT_FOUND")
        if ChipReplacement.objects.filter(
            old_tag=line.tag, status=ReplacementStatus.REQUESTED
        ).exists():
            raise ConflictError.from_code("CHIP_REPLACEMENT_OPEN")
        row = ChipReplacement(line=line, old_tag=line.tag, reason=reason, requested_by=actor)
        row.stamp(actor)
        row.save()
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity=ENTITY_REPLACEMENT,
            entity_id=row.pk,
            after={"tag": line.tag.uid, "reason": reason},
        )
    return row


def decide_replacement(
    *, actor: Any, replacement: ChipReplacement, approve: bool, note: str = ""
) -> ChipReplacement:
    """DSCC approves (the old chip is blocked and the line gets a new chip, to be installed
    again) or rejects, with a reason."""
    note = (note or "").strip()[:300]
    if not note:
        raise _err("CHIP_REASON_REQUIRED")
    with transaction.atomic():
        row = ChipReplacement.objects.select_for_update().get(pk=replacement.pk)
        if row.status != ReplacementStatus.REQUESTED:
            raise _err("CHIP_REPLACEMENT_STATE")
        row.decided_by = actor
        row.decided_at = timezone.now()
        row.decision_note = note
        if not approve:
            row.status = ReplacementStatus.REJECTED
        else:
            line = ChipAllocationLine.objects.select_for_update().get(pk=row.line_id)
            fresh = list(stock(lock=True)[:1])
            if not fresh:
                raise _err("CHIP_ALLOCATION_NO_STOCK", have=0, wanted=1)
            old = Tag.objects.get(pk=row.old_tag_id)
            # a clone alarm may have blocked it already: that chip needs replacing most (B-114)
            if old.status not in (TagStatus.BLOCKED, TagStatus.RETIRED):
                services.block(actor=actor, tag=old, reason=f"replaced: {note}")
            services.issue(actor=actor, tag=fresh[0], note=f"replaces {old.uid}")
            line.tag = fresh[0]
            line.installed_at = None
            line.installed_by = None
            line.install_photo = None
            line.stamp(actor)
            line.save()
            row.new_tag = fresh[0]
            row.status = ReplacementStatus.APPROVED
        row.stamp(actor)
        row.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY_REPLACEMENT,
            entity_id=row.pk,
            before={"status": ReplacementStatus.REQUESTED},
            after={"status": row.status, "note": note},
        )
    return row


# ------------------------------------------------------------------ the chip of a chassis

# what an officer reads for each reason a check failed (a citizen never reads any of it)
_REASONS: dict[str, tuple[str, str]] = {
    Reason.MALFORMED: ("ঠিকানাটি এই সিস্টেমের ট্যাপ নয়", "the address is not a tap of this system"),
    Reason.KEYS_NOT_CONFIGURED: ("চিপের কী সাজানো নেই", "the chip keys are not configured"),
    Reason.UNKNOWN_KEY: ("অচেনা কী নম্বর", "unknown key number"),
    Reason.BAD_PICC: ("চিপের উত্তর পড়া গেল না", "the chip's answer could not be read"),
    Reason.UNKNOWN_TAG: ("নিবন্ধিত চিপ নয় (বিদেশি চিপ)", "not a registered chip (foreign)"),
    Reason.KIND_MISMATCH: ("চিপের ধরন মেলেনি", "wrong kind of chip"),
    Reason.NOT_PERSONALISED: ("চিপ প্রস্তুত করা হয়নি", "the chip was not personalised"),
    Reason.TAG_BLOCKED: ("চিপ আটকানো", "the chip is blocked"),
    Reason.TAG_RETIRED: ("চিপ বাতিল", "the chip is retired"),
    Reason.SIMULATED_REFUSED: ("পরীক্ষামূলক চিপ এখানে চলে না", "a simulated chip is not accepted"),
    Reason.BAD_CMAC: ("চিপ নকল: সিএমএসি মেলেনি", "cloned chip: the MAC does not match"),
    Reason.BAD_TAM: ("চিপ নকল: প্রশ্নের উত্তর ভুল", "cloned chip: wrong answer to the challenge"),
    Reason.TID_MISMATCH: ("চিপ নকল: টিআইডি মেলেনি", "cloned chip: the TID does not match"),
    Reason.REPLAY: ("একই ট্যাপ আবার: নতুন করে ট্যাপ করুন", "the same tap again: tap the chip anew"),
    Reason.COUNTER_BACKWARDS: ("চিপ নকল: কাউন্টার পিছিয়েছে", "cloned chip: counter went back"),
    Reason.TAMPER_OPEN: ("টেম্পার লুপ খোলা", "the tamper loop is open"),
    Reason.CONTEXT_MISMATCH: ("চিপ অন্য চেসিসের", "the chip belongs to another chassis"),
    Reason.NOT_BOUND: ("চিপ কোনো চেসিসের সাথে যুক্ত নয়", "the chip is not bound to a chassis"),
    Reason.UNAUTHENTICATED: ("চিপ প্রমাণিত নয়", "the chip is not authenticated"),
    Reason.QR_UNKNOWN: ("কিউআর কোড চেনা যায়নি", "the QR code is not a live plate code"),
    Reason.QR_MISMATCH: ("কিউআর অন্য নিবন্ধনের", "the QR belongs to another registration"),
    Reason.WRONG_PLATE_TAG: ("এই প্লেটের ট্যাগ নয়", "not the tag ordered for this plate"),
}  # fmt: skip
# a tap that proves nothing about the chassis: the officer taps again, nothing is recorded as a
# result (the check itself is a ``TagEvent``)
RETRY_REASONS = frozenset(
    {
        Reason.MALFORMED,
        Reason.REPLAY,
        Reason.KEYS_NOT_CONFIGURED,
        # a half-copied or garbled address, or the plate's chip tapped by mistake: the inspector
        # taps again; it must not freeze a chassis for a slip of the thumb
        Reason.BAD_PICC,
        Reason.UNKNOWN_KEY,
        Reason.KIND_MISMATCH,
    }
)
# the failures that really say "this is not the chassis's chip" (they alert on the road)
MISMATCH_REASONS = frozenset(
    {
        Reason.CONTEXT_MISMATCH,
        Reason.NOT_BOUND,
        Reason.TAMPER_OPEN,
        Reason.UNKNOWN_TAG,
        Reason.BAD_CMAC,
        Reason.BAD_TAM,
        Reason.TID_MISMATCH,
        Reason.COUNTER_BACKWARDS,
    }
)
VERIFICATION_KEY = "chassis_chip"


def reason_text(code: str) -> tuple[str, str]:
    """(bn, en) wording of a failure reason, for staff."""
    return _REASONS.get(code, (code or "ব্যর্থ", code or "failed"))


def chassis_chip(chassis_id: Any) -> Tag | None:
    """The chip fixed to a chassis (the live one, else the newest blocked one), or None."""
    found = list(
        Tag.objects.filter(
            kind=TagKind.CHASSIS_CHIP, bound_type=BoundType.CHASSIS, bound_id=chassis_id
        )
        .exclude(status=TagStatus.RETIRED)
        .order_by("-created_at")
    )
    live = [t for t in found if t.status != TagStatus.BLOCKED]
    chosen = live or found
    if chosen:
        return chosen[0]
    # fail closed (X13.2 review): a chip installed on this chassis number that was never tied to
    # the record (the chassis came in by a path that did not attach it) still makes the chassis a
    # chipped one; its check then says NOT_BOUND, fails and freezes
    master = ChassisMaster.objects.filter(pk=chassis_id).only("chassis_no", "manufacturer").first()
    if master is None:
        return None
    line = installed_line(master.manufacturer, master.chassis_no)
    return line.tag if line is not None else None


def has_chip(chassis_id: Any) -> bool:
    return chassis_chip(chassis_id) is not None


def chip_required_for(model: ApprovedModel) -> bool:
    """Is a chip needed to enter a chassis of this model? On, with a cut-over date, and the model
    approved on or after it (a model approved before it is not affected)."""
    from apps.fleet import chassis_policy

    if not chassis_policy.active().chip:  # X16: the chip protection switch
        return False
    if not settings_store.get_value("CHASSIS_CHIP_REQUIRED"):
        return False
    raw = str(settings_store.get_value("CHASSIS_CHIP_REQUIRED_FROM") or "").strip()
    if not raw:
        return False
    from datetime import date

    try:
        since = date.fromisoformat(raw)
    except ValueError:
        return False
    approved = model.approved_on or timezone.localdate(model.created_at)
    return approved >= since


def installed_line(maker: Manufacturer, chassis_no: str) -> ChipAllocationLine | None:
    number = normalise_serial(chassis_no)
    return (
        ChipAllocationLine.objects.select_related("tag")
        .filter(
            chassis_no=number,
            allocation__manufacturer=maker,
            installed_at__isnull=False,
        )
        .exclude(tag__status__in=[TagStatus.BLOCKED, TagStatus.RETIRED])
        .first()
    )


def assert_number_not_reserved(*, maker: Manufacturer, chassis_no: str) -> None:
    """A chassis number DSCC gave to one maker's chip cannot be entered by another maker."""
    if (
        ChipAllocationLine.objects.filter(chassis_no=normalise_serial(chassis_no))
        .exclude(allocation__manufacturer=maker)
        .exists()
    ):
        raise _err("CHIP_CHASSIS_NO_TAKEN")


def require_for_new_chassis(*, maker: Manufacturer, model: ApprovedModel, chassis_no: str) -> None:
    """A chassis of a model that needs a chip cannot be entered without an installed one."""
    if chip_required_for(model) and installed_line(maker, chassis_no) is None:
        raise _err("CHASSIS_CHIP_REQUIRED", chassis_no=normalise_serial(chassis_no))


def attach(*, actor: Any, maker: Manufacturer, chassis: ChassisMaster) -> None:
    """The chassis record exists: fix its installed chip to it (if it has one)."""
    line = installed_line(maker, chassis.chassis_no)
    if line is not None:
        _bind(actor, line, chassis)


# ------------------------------------------------------------------ the check


def _judged(check: verification.TagCheck) -> str:
    """The reason a tap fails **for a chassis chip**, or "". A chassis chip must report a closed
    tamper loop whatever ``TAG_TAMPER_POLICY`` says (that setting only decides what other tags
    do): an open loop, or one that reported nothing, is not a pass."""
    if not check.ok:
        return check.reason
    if check.tamper != TamperState.CLOSED or Flag.TAMPER_OPEN in check.flags:
        return Reason.TAMPER_OPEN
    return ""


def _result_of(
    check: verification.TagCheck, actor: Any, *, reason: str = "", chassis_id: Any = None
) -> dict[str, Any]:
    failed = bool(reason)
    return {
        "outcome": Outcome.FAIL if failed else check.outcome,
        "ok": not failed,
        "reason": reason,
        "chassis": str(chassis_id) if chassis_id else None,
        "uid": check.uid,
        "counter": check.counter,
        "tamper": check.tamper,
        "match": check.match,
        "flags": list(check.flags),
        "event_id": str(check.event.pk) if check.event else None,
        "checked_at": timezone.now().isoformat(),
        "checked_by": str(getattr(actor, "pk", "")),
    }


def _officer(
    check: verification.TagCheck, *, retry: bool, recorded: bool, reason: str | None = None
) -> dict[str, Any]:
    reason = check.reason if reason is None else reason
    bn, en = reason_text(reason) if reason else ("", "")
    failed = {"outcome": Outcome.FAIL, "ok": False, "reason": reason} if reason else {}
    return {
        **check.officer_view(),
        **failed,
        "reason_text": {"bn": bn, "en": en},
        "retry": retry,
        "recorded": recorded,
    }


def _alert(
    chassis_id: Any, reason: str, *, frozen: bool, inspection_no: str = "", actor: Any = None
) -> None:
    events.emit(
        "chassis.chip_mismatch",
        payload={
            "chassis": str(chassis_id),
            "reason": reason,
            "inspection_no": inspection_no,
            "frozen": frozen,
        },
        actor=actor,
    )


def check_for_inspection(*, actor: Any, inspection: Any, url: str) -> dict[str, Any]:
    """The inspector taps the chassis chip at the fitness inspection. The result is produced here
    (never sent by the client) and kept in ``Inspection.verification["chassis_chip"]``. A chip that
    is not this chassis's, a clone, a blocked or unbound chip, or an open tamper loop fails it and
    **freezes the chassis** and alerts DSCC and Police. A tap that proves nothing (an unreadable
    address, the same tap again) is only answered, so the inspector can tap again. A recorded result
    is final for the inspection (a later inspection checks again)."""
    from apps.compliance import serials
    from apps.compliance.models import Inspection
    from apps.fleet import protection
    from apps.fleet.enums import FreezeReason

    with transaction.atomic():
        insp = Inspection.objects.select_for_update().get(pk=inspection.pk)
        if insp.completed_at is not None:
            raise _err("INSPECTION_NOT_OPEN")
        chassis = serials.chassis_of(insp)
        if chassis is None or not has_chip(chassis.pk):
            raise _err("CHIP_NONE_ON_CHASSIS")
        if (insp.verification or {}).get(VERIFICATION_KEY):
            raise ConflictError.from_code("CHIP_ALREADY_CHECKED")
        check = verification.verify_nfc(
            url,
            context=verification.Context(chassis_id=chassis.pk),
            actor=actor,
            place=f"inspection {insp.inspection_no}",
        )
        if not check.ok and check.reason in RETRY_REASONS:
            return _officer(check, retry=True, recorded=False)
        reason = _judged(check)
        result = _result_of(check, actor, reason=reason, chassis_id=chassis.pk)
        insp.verification = {**(insp.verification or {}), VERIFICATION_KEY: result}
        insp.stamp(actor)
        insp.save(update_fields=["verification", "updated_at", "updated_by"])
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="compliance.inspection",
            entity_id=insp.pk,
            after={"chassis_chip": {"outcome": result["outcome"], "reason": reason}},
        )
        if reason:
            protection.freeze(
                chassis_id=chassis.pk, reason=FreezeReason.CHIP_MISMATCH, actor=actor, alert=False
            )
            _alert(chassis.pk, reason, frozen=True, inspection_no=insp.inspection_no, actor=actor)
    return _officer(check, retry=False, recorded=True, reason=reason)


def check_on_road(*, actor: Any, vehicle: Any, url: str) -> dict[str, Any]:
    """Any officer taps a vehicle's chassis chip from its profile. Nothing is frozen (the owner
    works in the meantime); a real failure alerts DSCC and Police."""
    chassis_id = getattr(vehicle, "chassis_master_id", None)
    if chassis_id is None or not has_chip(chassis_id):
        raise _err("CHIP_NONE_ON_CHASSIS")
    check = verification.verify_nfc(
        url,
        context=verification.Context(chassis_id=chassis_id),
        actor=actor,
        place="vehicle profile",
    )
    reason = _judged(check)
    retry = reason in RETRY_REASONS
    if reason and reason in MISMATCH_REASONS:
        _alert(chassis_id, reason, frozen=False, actor=actor)
    return _officer(check, retry=retry, recorded=False, reason=reason)


def inspection_state(insp: Any) -> dict[str, Any]:
    """What the inspection screen shows: whether a chip check is needed and what it found."""
    from apps.compliance import serials

    stored = (insp.verification or {}).get(VERIFICATION_KEY)
    if stored:  # a recorded result stays visible after the inspection is complete
        return {"required": True, "present": True, "result": stored}
    from apps.fleet import chassis_policy

    chassis = serials.chassis_of(insp)
    present = chassis is not None and has_chip(chassis.pk)
    required = present and chassis_policy.active().chip
    return {"required": required, "present": present, "result": None}


def failed_in(insp: Any) -> bool:
    """A recorded chip result that failed (``complete_inspection`` fails the inspection)."""
    stored: dict[str, Any] = (insp.verification or {}).get(VERIFICATION_KEY) or {}
    return bool(stored) and stored.get("outcome") != Outcome.PASS


def passed_in(insp: Any) -> bool:
    stored: dict[str, Any] = (insp.verification or {}).get(VERIFICATION_KEY) or {}
    return bool(stored) and stored.get("outcome") == Outcome.PASS
