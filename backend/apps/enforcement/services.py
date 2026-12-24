"""Enforcement services (W10.1, X1.3): file cases, attach evidence, impose and settle fines, and
follow the fine's money (paid, reversed, refunded)."""

from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.core import audit, events, numbering, settings_store
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.messages import message_pair
from apps.core.models import File
from apps.finance import invoices
from apps.finance.enums import FeeCode, InvoiceKind, InvoiceStatus
from apps.finance.models import Invoice
from apps.fleet import selectors as fleet_selectors
from apps.fleet.models import Registration, Vehicle
from apps.geo.models import Ward
from apps.iam import selectors as iam_selectors
from apps.iam.enums import ScopeType
from apps.person.models import DriverProfile, Person
from apps.police.models import PoliceDivision

from . import filing, offences, payers
from .enums import (
    ACCIDENT_MOVES,
    CLOSED_ACCIDENT_STATUSES,
    AccidentStatus,
    CaseStatus,
    Injury,
    PersonRole,
    SubjectType,
)
from .models import (
    EnfAccident,
    EnfAccidentFile,
    EnfAccidentPerson,
    EnfAccidentVehicle,
    EnfCase,
    EnfEvidence,
    EnfOffenceType,
)

RECORD_VIOLATION = "violation.record"
RECORD_ACCIDENT = "accident.record"
MANAGE_ACCIDENT = "accident.manage"
FINE_DUE_DAYS = "ENF_FINE_DUE_DAYS"


def _require_permission(actor: Any, code: str) -> None:
    if not (iam_selectors.is_super_admin(actor) or iam_selectors.effective_access(actor).has(code)):
        bn, en = "অনুমতি নেই।", "Permission required."
        raise BusinessRuleError("PERMISSION_REQUIRED", bn, en, status=403)


def require_area(actor: Any, code: str, division_id: Any, zone_id: Any = None) -> None:
    """The division must be real, and inside the actor's scope for ``code`` (or the vehicle's
    zone must be, for a zone-scoped DSCC officer)."""
    if not PoliceDivision.objects.filter(pk=division_id, is_active=True).exists():
        raise BusinessRuleError.from_code("POLICE_DIVISION_UNKNOWN")
    if iam_selectors.is_super_admin(actor):
        return
    for scope in iam_selectors.effective_access(actor).scopes_for(code):
        ids = {str(i) for i in scope.ids}
        if scope.type == ScopeType.ALL:
            return
        if scope.type == ScopeType.POLICE_DIVISION and str(division_id) in ids:
            return
        if scope.type == ScopeType.OP_ZONE and zone_id is not None and str(zone_id) in ids:
            return
    bn, en = message_pair("OUTSIDE_YOUR_AREA")
    raise BusinessRuleError("OUTSIDE_YOUR_AREA", bn, en, status=403)


def _evidence_file(actor: Any, case: EnfCase, file_id: Any) -> File:
    """Only the officer's own evidence uploads, each once per case: a bare file id must never pull
    someone else's document into a case."""
    f = File.objects.filter(pk=file_id, uploaded_by=actor, purpose=FilePurpose.EVIDENCE).first()
    if f is None:
        raise BusinessRuleError.from_code("EVIDENCE_FILE_NOT_FOUND")
    if EnfEvidence.objects.filter(case=case, file=f).exists():
        raise BusinessRuleError.from_code("EVIDENCE_ALREADY_ATTACHED")
    return f


def _add_evidence(actor: Any, case: EnfCase, file_id: Any, request: Any) -> EnfEvidence:
    f = _evidence_file(actor, case, file_id)
    evidence = EnfEvidence(
        case=case, file=f, sha256=f.sha256 or "", captured_at=timezone.now(), captured_by=actor
    )
    evidence.stamp(actor)
    evidence.save()
    audit.record(
        actor=actor,
        action=AuditAction.CREATE,
        entity="enforcement.evidence",
        entity_id=evidence.pk,
        after={"case_no": case.case_no, "file_id": str(f.pk), "sha256": evidence.sha256},
        request=request,
    )
    return evidence


def _get_offence(offence_code: str) -> EnfOffenceType:
    try:
        return EnfOffenceType.objects.get(offence_code=offence_code, is_active=True)
    except EnfOffenceType.DoesNotExist as exc:
        raise BusinessRuleError.from_code("OFFENCE_NOT_FOUND", code=offence_code) from exc


def _ward(ward_id: Any) -> Ward | None:
    if not ward_id:
        return None
    ward = Ward.objects.filter(pk=ward_id, is_active=True).first()
    if ward is None:
        raise BusinessRuleError.from_code("ADDRESS_WARD_UNKNOWN")
    return ward


def file_case(*, offence_code: str, **kwargs: Any) -> EnfCase:
    """File one Rule 19 case (``file_cases`` with a single offence)."""
    return file_cases(offence_codes=[offence_code], **kwargs)[0]


def file_cases(
    *,
    actor: Any,
    offence_codes: list[str],
    subject_type: str,
    subject_id: Any,
    police_division_id: Any,
    driver_profile_id: Any = None,
    occurred_at: datetime | None = None,
    place: str = "",
    ward_id: Any = None,
    notes: str = "",
    evidence_file_ids: list[Any] | None = None,
    warn_duplicate: bool = False,
    request: Any = None,
) -> list[EnfCase]:
    """File one case per offence against one subject, all or none: each case has its own number,
    evidence rows and FINE invoice (ADR-X37).

    Who pays is decided by ``payers.resolve`` and stored on the case. The fine comes from the
    offence's version in effect today (the repeat amount for the same offence against the same
    subject within ``ENF_REPEAT_WINDOW_DAYS``); the FINE fee row gives the payee (treasury), Tax
    and whether VAT may apply. The invoice falls due after ``ENF_FINE_DUE_DAYS``, is built
    complete once and never rewritten (X1.3). A vehicle case's invoice carries the registration,
    so the fine counts in that zone's revenue and arrears.

    ``warn_duplicate`` (the API, until the officer confirms): refuse with
    ``CASE_POSSIBLE_DUPLICATE`` when the same incident seems to have a case already (X11 D-02).

    Idempotency: the API passes a retry key (``idempotency.run_once``).
    """
    codes = list(dict.fromkeys(offence_codes))
    if not codes:
        raise BusinessRuleError.from_code("CASE_OFFENCE_REQUIRED")
    chosen = [_get_offence(code) for code in codes]
    _require_permission(actor, RECORD_VIOLATION)
    now = timezone.now()
    if occurred_at is not None and occurred_at > now:
        raise BusinessRuleError.from_code("CASE_TIME_IN_FUTURE")
    ward = _ward(ward_id)

    with transaction.atomic():
        # the registration is held while its owner is read: transfers and service requests take
        # that lock first, so a transfer cannot slip between the answer and the case. The vehicle
        # row is not locked (the case has no key to it): holding it here, with the registration
        # key checked only at commit, deadlocked with a request that holds the registration.
        if subject_type == SubjectType.VEHICLE:
            list(
                Registration.objects.select_for_update()
                .filter(vehicle_id=subject_id)
                .order_by("pk")
                .values_list("pk", flat=True)
            )
        subject = payers.resolve(
            subject_type=subject_type, subject_id=subject_id, driver_profile_id=driver_profile_id
        )
        require_area(actor, RECORD_VIOLATION, police_division_id, subject.zone_id)
        filing.require_assigned_driver(actor, subject)
        # one filing of an offence at a time: two cases filed together against the same subject
        # must not both count as the first (repeat amount). Locked in one order for every filing.
        locked = set(
            EnfOffenceType.objects.select_for_update()
            .filter(pk__in=[o.pk for o in chosen], is_active=True)
            .order_by("pk")
            .values_list("pk", flat=True)
        )
        for offence in chosen:  # taken out of use while this filing waited
            if offence.pk not in locked:
                raise BusinessRuleError.from_code("OFFENCE_NOT_FOUND", code=offence.offence_code)
        if warn_duplicate:
            _refuse_same_incident(chosen, subject, occurred_at or now)
        common = {
            "actor": actor,
            "subject": subject,
            "police_division_id": police_division_id,
            "occurred_at": occurred_at or now,
            "place": place.strip()[:200],
            "ward": ward,
            "notes": notes.strip()[:500],
            "evidence_file_ids": evidence_file_ids or [],
            "request": request,
        }
        return [_file_one(offence=offence, **common) for offence in chosen]


def _refuse_same_incident(
    chosen: list[EnfOffenceType], subject: payers.Subject, occurred_at: datetime
) -> None:
    earlier = [
        number
        for offence in chosen
        for number in offences.same_incident(
            offence=offence,
            subject_type=subject.subject_type,
            subject_id=subject.subject_id,
            occurred_at=occurred_at,
            person_id=subject.payer.pk if subject.payer else None,
            payer_role=subject.payer_role,
        )
    ]
    if earlier:
        error = ConflictError.from_code("CASE_POSSIBLE_DUPLICATE", cases=", ".join(earlier))
        error.data = {"case_nos": earlier}
        raise error


def _file_one(
    *,
    actor: Any,
    offence: EnfOffenceType,
    subject: payers.Subject,
    police_division_id: Any,
    occurred_at: datetime,
    place: str,
    ward: Ward | None,
    notes: str,
    evidence_file_ids: list[Any],
    request: Any,
) -> EnfCase:
    quote = offences.fine_for(
        offence=offence,
        subject_type=subject.subject_type,
        subject_id=subject.subject_id,
        person_id=subject.payer.pk if subject.payer else None,
        payer_role=subject.payer_role,
    )
    today = timezone.localdate()
    case_no = numbering.case_no(today.year)
    case = EnfCase(
        case_no=case_no,
        offence_type=offence,
        offence_fine=quote.version,
        is_repeat=quote.is_repeat,
        subject_type=subject.subject_type,
        subject_id=subject.subject_id,
        registration=subject.registration,
        application=subject.application,
        driver_profile=subject.driver_profile,
        owner_person=subject.payer,
        payer_role=subject.payer_role,
        vehicle_owner_person=subject.vehicle_owner,
        licence_no=subject.licence.licence_no if subject.licence else "",
        occurred_at=occurred_at,
        place=place,
        ward=ward,
        notes=notes,
        police_division_id=police_division_id,
        status=CaseStatus.FILED,
        fine_amount=quote.amount,
        filed_by=actor,
    )
    case.stamp(actor)
    case.save()

    for file_id in evidence_file_ids:
        _add_evidence(actor, case, file_id, request)

    invoice = invoices.create_invoice(
        actor=actor,
        kind=InvoiceKind.FINE,
        lines=[(FeeCode.FINE, 1)],
        payer_person=subject.payer,
        registration=subject.registration,  # zone revenue and arrears (never the application:
        case_id=case.pk,  # its own flows would cancel or count the fine)
        unit_amounts={FeeCode.FINE: quote.amount},
        vat_off=() if quote.version.vat_applicable else (FeeCode.FINE,),
        due_date=today + timedelta(days=int(settings_store.get_value(FINE_DUE_DAYS))),
        note=f"Fine for case {case_no} ({offence.offence_code})",
        request=request,
    )
    case.fine_invoice = invoice
    case.stamp(actor)
    case.save(update_fields=["fine_invoice", "updated_at", "updated_by"])

    audit.record(
        actor=actor,
        action=AuditAction.CREATE,
        entity="enforcement.case",
        entity_id=case.pk,
        after={
            "case_no": case_no,
            "offence_code": offence.offence_code,
            "offence_fine_id": str(quote.version.pk),
            "subject_type": subject.subject_type,
            "payer_person_id": str(subject.payer.pk) if subject.payer else None,
            "payer_role": subject.payer_role,
            "identified_driver_id": str(subject.driver_profile.pk)
            if subject.driver_profile
            else None,
            "occurred_at": occurred_at.isoformat(),
            "place": place,
            "ward_id": str(ward.pk) if ward else None,
            "notes": notes,
            "fine_amount": str(quote.amount),
            "is_repeat": quote.is_repeat,
            "invoice_no": invoice.invoice_no,
            "invoice_total": str(invoice.total),
            "payee": invoice.payee.code,
        },
        request=request,
    )
    events.emit(
        "enforcement.case_filed",
        payload={
            "case_id": case.pk,
            "case_no": case_no,
            "offence_code": offence.offence_code,
            "fine_amount": str(quote.amount),
        },
        actor=actor,
    )
    return case


# ---------------------------------------------------------------------------- transitions


def _net_paid(invoice: Invoice) -> Decimal:
    """What the payer has paid on the invoice and not been given back."""
    from apps.finance.enums import RefundStatus
    from apps.finance.models import Refund

    refunded = (  # an overpayment never counted in paid_total, nor does its refund
        Refund.objects.filter(invoice=invoice, status=RefundStatus.PAID_OUT)
        .exclude(payment__failure_code="OVERPAYMENT")
        .aggregate(t=Sum("amount"))["t"]
    )
    return max(Decimal("0"), Decimal(invoice.paid_total) - Decimal(refunded or 0))


def _lock(case: EnfCase) -> tuple[EnfCase, Invoice | None]:
    """Lock the fine invoice, then the case: the order a payment takes (its paid hook locks the
    case after the invoice), so a transition racing a payment waits instead of deadlocking
    (AGENTS.md rule 16). The case's invoice never changes after filing."""
    invoice_id = EnfCase.objects.filter(pk=case.pk).values_list("fine_invoice_id", flat=True)[0]
    invoice = (
        Invoice.objects.select_for_update().get(pk=invoice_id) if invoice_id is not None else None
    )
    locked = EnfCase.objects.select_for_update().get(pk=case.pk)
    if locked.is_closed:
        raise BusinessRuleError.from_code("CASE_ALREADY_CLOSED")
    return locked, invoice


def _close_unpaid_invoice(invoice: Invoice | None, actor: Any, reason: str) -> None:
    """A case closed without the fine: an unpaid invoice is cancelled; one holding money, or with
    a payment on its way, refuses the transition."""
    if invoice is None or invoice.status in (InvoiceStatus.CANCELLED, InvoiceStatus.REFUNDED):
        if invoice is not None and _net_paid(invoice) > 0:
            raise BusinessRuleError.from_code("CASE_PART_PAID")
        return
    if invoices.payment_on_its_way(invoice):
        raise BusinessRuleError.from_code("CASE_PAYMENT_PENDING")
    if invoice.status == InvoiceStatus.PARTIAL or (
        invoice.status != InvoiceStatus.PAID and _net_paid(invoice) > 0
    ):
        raise BusinessRuleError.from_code("CASE_PART_PAID")
    if invoice.status == InvoiceStatus.UNPAID:
        invoices.cancel_invoice(invoice=invoice, actor=actor, reason=reason)


def _move(
    *,
    case: EnfCase,
    actor: Any,
    to: str,
    event: str,
    resolution_note: str,
    request: Any,
    extra: dict[str, Any] | None = None,
) -> EnfCase:
    before = case.status
    case.status = to
    case.resolved_by = actor if getattr(actor, "pk", None) else None
    case.resolved_at = timezone.now()
    case.resolution_note = resolution_note[:300]
    case.stamp(actor)
    case.save(
        update_fields=[
            "status",
            "resolved_by",
            "resolved_at",
            "resolution_note",
            "updated_at",
            "updated_by",
        ]
    )
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="enforcement.case",
        entity_id=case.pk,
        before={"status": before},
        after={"status": to, **(extra or {})},
        request=request,
    )
    events.emit(event, payload={"case_id": case.pk, "case_no": case.case_no}, actor=actor)
    return case


def settle_case(
    *,
    case: EnfCase,
    actor: Any,
    resolution_note: str = "",
    request: Any = None,
) -> EnfCase:
    """Settle a filed case by hand. Its fine is closed with it: an unpaid invoice is cancelled; a
    part-paid one refuses (take the rest, or forward to court)."""
    _require_permission(actor, "case.manage")
    with transaction.atomic():
        locked, invoice = _lock(case)
        if invoice is None or invoice.status != InvoiceStatus.PAID:
            _close_unpaid_invoice(invoice, actor, "Case settled")
        return _move(
            case=locked,
            actor=actor,
            to=CaseStatus.SETTLED,
            event="enforcement.case_settled",
            resolution_note=resolution_note,
            request=request,
            extra={"settled_by": "officer"},
        )


def forward_to_court(
    *,
    case: EnfCase,
    actor: Any,
    resolution_note: str = "",
    request: Any = None,
) -> EnfCase:
    """Forward a filed case to court. The court decides the penalty: an unpaid fine invoice is
    cancelled (ADR-X19); money already paid stays on its invoice for finance to refund."""
    _require_permission(actor, "case.manage")
    with transaction.atomic():
        locked, invoice = _lock(case)
        if invoice is not None and invoices.payment_on_its_way(invoice):
            raise BusinessRuleError.from_code("CASE_PAYMENT_PENDING")
        if invoice is not None and invoice.status == InvoiceStatus.UNPAID:
            invoices.cancel_invoice(invoice=invoice, actor=actor, reason="Case forwarded to court")
        return _move(
            case=locked,
            actor=actor,
            to=CaseStatus.FORWARDED_TO_COURT,
            event="enforcement.case_forwarded",
            resolution_note=resolution_note,
            request=request,
        )


def withdraw_case(
    *,
    case: EnfCase,
    actor: Any,
    resolution_note: str = "",
    request: Any = None,
) -> EnfCase:
    """Withdraw a filed case, only while nothing of its fine is paid: the unpaid invoice is
    cancelled. A paid or part-paid fine refuses."""
    _require_permission(actor, "case.manage")
    with transaction.atomic():
        locked, invoice = _lock(case)
        # judged by the money held, not the status: a fine refunded in full may be withdrawn
        if invoice is not None and invoice.status == InvoiceStatus.PAID and _net_paid(invoice) > 0:
            raise BusinessRuleError.from_code(
                "CASE_FINE_PAID"
                if _net_paid(invoice) >= Decimal(invoice.total)
                else "CASE_PART_PAID"
            )
        if invoice is not None and invoice.status != InvoiceStatus.PAID:
            _close_unpaid_invoice(invoice, actor, "Case withdrawn")
        return _move(
            case=locked,
            actor=actor,
            to=CaseStatus.WITHDRAWN,
            event="enforcement.case_withdrawn",
            resolution_note=resolution_note,
            request=request,
        )


def attach_evidence(
    *,
    case: EnfCase,
    actor: Any,
    file_ids: list[Any],
    request: Any = None,
) -> list[EnfEvidence]:
    """Append evidence to an open case. Evidence rows are append-only (never edited/deleted)."""
    _require_permission(actor, RECORD_VIOLATION)
    if case.is_closed:
        raise BusinessRuleError.from_code("CASE_ALREADY_CLOSED")
    with transaction.atomic():
        locked = EnfCase.objects.select_for_update().get(pk=case.pk)
        if locked.is_closed:  # it may have been closed while we waited
            raise BusinessRuleError.from_code("CASE_ALREADY_CLOSED")
        return [_add_evidence(actor, locked, file_id, request) for file_id in file_ids]


# ---------------------------------------------------------------------------- finance hooks


def _case_of(invoice: Any) -> EnfCase | None:
    """The case of a fine invoice, locked (the caller holds the invoice lock)."""
    if invoice.kind != InvoiceKind.FINE or not invoice.case_id:
        return None
    return EnfCase.objects.select_for_update().filter(pk=invoice.case_id).first()


def invoice_paid_hook(invoice: Any) -> None:
    """Finance paid hook (inside the payment transaction, invoice locked): a fine paid in full
    settles its filed case."""
    if invoice.status != InvoiceStatus.PAID:
        return
    case = _case_of(invoice)
    if case is None or case.status != CaseStatus.FILED:
        return
    case.status = CaseStatus.SETTLED
    case.resolved_by = None
    case.resolved_at = invoice.paid_at or timezone.now()
    case.stamp(None)
    case.save(update_fields=["status", "resolved_by", "resolved_at", "updated_at", "updated_by"])
    audit.record(
        actor=None,
        action=AuditAction.UPDATE,
        entity="enforcement.case",
        entity_id=case.pk,
        before={"status": CaseStatus.FILED},
        after={"status": CaseStatus.SETTLED, "settled_by": "fine_paid"},
    )
    events.emit(
        "enforcement.case_settled",
        payload={"case_id": case.pk, "case_no": case.case_no},
        actor=None,
    )


def _reopen(invoice: Any, why: str) -> None:
    case = _case_of(invoice)
    if case is None or case.status != CaseStatus.SETTLED:
        return
    if invoice.status == InvoiceStatus.PAID and _net_paid(invoice) >= Decimal(invoice.total):
        return  # still fully paid (for example a refund of an overpayment)
    case.status = CaseStatus.FILED
    case.resolved_by = None
    case.resolved_at = None
    case.stamp(None)
    case.save(update_fields=["status", "resolved_by", "resolved_at", "updated_at", "updated_by"])
    audit.record(
        actor=None,
        action=AuditAction.UPDATE,
        entity="enforcement.case",
        entity_id=case.pk,
        before={"status": CaseStatus.SETTLED},
        after={"status": CaseStatus.FILED, "reopened_by": why, "invoice_status": invoice.status},
    )
    events.emit(
        "enforcement.case_reopened",
        payload={"case_id": case.pk, "case_no": case.case_no, "reason": why},
        actor=None,
    )


def guard_fine_invoice(invoice: Any) -> None:
    """Finance manual-cancel guard: a fine is closed through its case (withdraw, settle, forward),
    never by cancelling the invoice by hand, or the case would stay FILED with nothing to pay."""
    if invoice.kind == InvoiceKind.FINE and invoice.case_id:
        raise BusinessRuleError.from_code("INVOICE_OF_CASE")


def invoice_reversed_hook(invoice: Any) -> None:
    """Finance reversed hook: the fine's payment was reversed, so its settled case is FILED again
    (X1.3). Runs inside the reversal transaction, invoice locked first."""
    _reopen(invoice, "payment_reversed")


def invoice_refunded_hook(invoice: Any) -> None:
    """Finance refunded hook: money of the fine was given back, so the case is FILED again."""
    _reopen(invoice, "payment_refunded")


def _require_any_area(actor: Any, code: str, division_id: Any, zone_ids: list[Any]) -> None:
    """The division in the actor's scope, or (a zone officer) one of the vehicles' zones."""
    error: BusinessRuleError | None = None
    for zone_id in zone_ids or [None]:
        try:
            require_area(actor, code, division_id, zone_id)
            return
        except BusinessRuleError as exc:
            if exc.code != "OUTSIDE_YOUR_AREA":
                raise
            error = exc
    if error is not None:
        raise error


def _involved_vehicle(entry: dict[str, Any], on: date) -> dict[str, Any]:
    """One involved vehicle: its records, and the owner on the day when it is registered here."""
    vehicle = driver = owner = None
    if entry.get("vehicle_id"):
        vehicle = Vehicle.objects.filter(pk=entry["vehicle_id"]).first()
        if vehicle is None:
            raise BusinessRuleError.from_code("VEHICLE_NOT_FOUND")
    if entry.get("driver_profile_id"):
        driver = DriverProfile.objects.filter(pk=entry["driver_profile_id"]).first()
        if driver is None:
            raise BusinessRuleError.from_code("DRIVER_NOT_FOUND")
    if entry.get("owner_person_id"):
        owner = Person.objects.filter(pk=entry["owner_person_id"]).first()
        if owner is None:
            raise BusinessRuleError.from_code("OWNER_NOT_FOUND")
    description = str(entry.get("description") or "").strip()[:150]
    if vehicle is None and driver is None and owner is None and not description:
        raise BusinessRuleError.from_code("ACCIDENT_SUBJECT_REQUIRED")
    if vehicle is not None:  # the register's owner on that day wins over a named one
        held = fleet_selectors.current_owner(vehicle, on)
        owner = held.person if held else owner
    return {
        "vehicle": vehicle,
        "driver_profile": driver,
        "owner_person": owner,
        "description": description,
    }


def _involved_person(entry: dict[str, Any]) -> dict[str, Any]:
    """A person of the register (by person or driver profile), else the typed name."""
    person = None
    if entry.get("driver_profile_id"):
        profile = DriverProfile.objects.filter(pk=entry["driver_profile_id"]).first()
        if profile is None:
            raise BusinessRuleError.from_code("DRIVER_NOT_FOUND")
        person = profile.person
    elif entry.get("person_id"):
        person = Person.objects.filter(pk=entry["person_id"]).first()
        if person is None:
            raise BusinessRuleError.from_code("PERSON_NOT_FOUND")
    name = str(entry.get("name") or "").strip()[:150]
    if person is None and not name:
        raise BusinessRuleError.from_code("ACCIDENT_PERSON_NAME_REQUIRED")
    role = str(entry.get("role") or "")
    injury = str(entry.get("injury") or Injury.NONE)
    if role not in PersonRole.values or injury not in Injury.values:
        raise BusinessRuleError.from_code("ACCIDENT_PERSON_INVALID")
    return {
        "person": person,
        "name": "" if person else name,
        "mobile": "" if person else str(entry.get("mobile") or "").strip()[:20],
        "role": role,
        "injury": injury,
        "note": str(entry.get("note") or "").strip()[:200],
    }


def _add_accident_file(actor: Any, accident: EnfAccident, file_id: Any, request: Any) -> None:
    f = File.objects.filter(pk=file_id, uploaded_by=actor, purpose=FilePurpose.EVIDENCE).first()
    if f is None:
        raise BusinessRuleError.from_code("EVIDENCE_FILE_NOT_FOUND")
    if EnfAccidentFile.objects.filter(accident=accident, file=f).exists():
        raise BusinessRuleError.from_code("EVIDENCE_ALREADY_ATTACHED")
    row = EnfAccidentFile(accident=accident, file=f, sha256=f.sha256 or "")
    row.stamp(actor)
    row.save()
    audit.record(
        actor=actor,
        action=AuditAction.CREATE,
        entity="enforcement.accident_file",
        entity_id=row.pk,
        after={"accident_no": accident.accident_no, "file_id": str(f.pk), "sha256": row.sha256},
        request=request,
    )


def record_accident(
    *,
    actor: Any,
    police_division_id: Any,
    accident_date: date,
    location_bn: str,
    location_en: str,
    vehicles: list[dict[str, Any]] | None = None,
    people: list[dict[str, Any]] | None = None,
    vehicle_id: Any | None = None,
    driver_profile_id: Any | None = None,
    owner_person_id: Any | None = None,
    accident_time: time | None = None,
    ward_id: Any = None,
    police_station: str = "",
    description_bn: str = "",
    description_en: str = "",
    file_ids: list[Any] | None = None,
    request: Any = None,
) -> EnfAccident:
    """Record a traffic accident (Rule 18) with the vehicles and people in it, all or nothing, and
    tell DSCC, the owners and the identified drivers. ``vehicle_id``, ``driver_profile_id`` and
    ``owner_person_id`` are the short form for one vehicle."""
    _require_permission(actor, RECORD_ACCIDENT)
    entries = list(vehicles or [])
    if vehicle_id or driver_profile_id or owner_person_id:
        entries.insert(
            0,
            {
                "vehicle_id": vehicle_id,
                "driver_profile_id": driver_profile_id,
                "owner_person_id": owner_person_id,
            },
        )
    today = timezone.localdate()
    involved = [_involved_vehicle(e, accident_date) for e in entries]
    persons = [_involved_person(e) for e in people or []]
    seen = [str(i["vehicle"].pk) for i in involved if i["vehicle"] is not None]
    if len(seen) != len(set(seen)):
        raise BusinessRuleError.from_code("ACCIDENT_VEHICLE_TWICE")
    zones = [i["vehicle"].op_zone_id for i in involved if i["vehicle"] is not None]
    _require_any_area(actor, RECORD_ACCIDENT, police_division_id, zones)
    if not involved and not persons:
        raise BusinessRuleError.from_code("ACCIDENT_SUBJECT_REQUIRED")
    now = timezone.localtime()
    if accident_date > today or (
        accident_date == today and accident_time is not None and accident_time > now.time()
    ):
        raise BusinessRuleError.from_code("ACCIDENT_DATE_IN_FUTURE")
    ward = _ward(ward_id)

    with transaction.atomic():
        accident = EnfAccident(
            accident_no=numbering.accident_no(today.year),
            police_division_id=police_division_id,
            police_station=police_station.strip()[:150],
            accident_date=accident_date,
            accident_time=accident_time,
            ward=ward,
            location_bn=location_bn,
            location_en=location_en,
            description_bn=description_bn[:500],
            description_en=description_en[:500],
            status=AccidentStatus.REPORTED,
            reported_by=actor,
        )
        accident.stamp(actor)
        accident.save()
        rows = []
        for data in involved:
            row = EnfAccidentVehicle(accident=accident, **data)
            row.stamp(actor)
            row.save()
            rows.append(row)
        for data in persons:
            person_row = EnfAccidentPerson(accident=accident, **data)
            person_row.stamp(actor)
            person_row.save()
        for file_id in dict.fromkeys(file_ids or []):
            _add_accident_file(actor, accident, file_id, request)

        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="enforcement.accident",
            entity_id=accident.pk,
            after={
                "accident_no": accident.accident_no,
                "accident_date": str(accident_date),
                "accident_time": str(accident_time) if accident_time else None,
                "police_division_id": str(police_division_id),
                "police_station": accident.police_station,
                "ward_id": str(ward.pk) if ward else None,
                "location_bn": accident.location_bn,
                "location_en": accident.location_en,
                "description_bn": accident.description_bn,
                "description_en": accident.description_en,
                "vehicles": [
                    {
                        "vehicle_id": str(r.vehicle_id) if r.vehicle_id else None,
                        "driver_profile_id": str(r.driver_profile_id)
                        if r.driver_profile_id
                        else None,
                        "owner_person_id": str(r.owner_person_id) if r.owner_person_id else None,
                        "description": r.description,
                    }
                    for r in rows
                ],
                "people": [
                    {
                        "person_id": str(p["person"].pk) if p["person"] else None,
                        "name": p["name"],
                        "mobile": p["mobile"],
                        "role": p["role"],
                        "injury": p["injury"],
                    }
                    for p in persons
                ],
            },
            request=request,
        )
        # one event per registered vehicle (its owner, driver, zone and Blue Book), or one for
        # an accident with none
        registered: list[EnfAccidentVehicle | None] = [r for r in rows if r.vehicle_id]
        if not registered:
            registered = [rows[0] if rows else None]
        for entry in registered:
            events.emit(
                "accident.recorded",
                payload={
                    "accident_id": accident.pk,
                    "accident_no": accident.accident_no,
                    "vehicle_id": str(entry.vehicle_id) if entry and entry.vehicle_id else None,
                    "involvement_id": str(entry.pk) if entry else None,
                    "accident_date": str(accident_date),
                },
                actor=actor,
            )
    return accident


def move_accident(
    *, actor: Any, accident: EnfAccident, to: str, note: str = "", request: Any = None
) -> EnfAccident:
    """REPORTED → UNDER_INVESTIGATION → CLOSED or FORWARDED, nothing else."""
    _require_permission(actor, MANAGE_ACCIDENT)
    with transaction.atomic():
        locked = EnfAccident.objects.select_for_update().get(pk=accident.pk)
        zones = list(
            locked.vehicles.filter(vehicle__isnull=False).values_list(
                "vehicle__op_zone_id", flat=True
            )
        )
        _require_any_area(actor, MANAGE_ACCIDENT, locked.police_division_id, zones)
        if to not in ACCIDENT_MOVES.get(locked.status, ()):
            raise ConflictError.from_code("ACCIDENT_MOVE_NOT_ALLOWED")
        before = locked.status
        locked.status = to
        if note.strip():  # a later step without a note keeps what was written before
            locked.resolution_note = note.strip()[:300]
        if to in CLOSED_ACCIDENT_STATUSES:
            locked.resolved_by = actor
            locked.resolved_at = timezone.now()
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="enforcement.accident",
            entity_id=locked.pk,
            before={"status": before},
            after={"status": to, "note": locked.resolution_note},
            request=request,
        )
        events.emit(
            "accident.status_changed",
            payload={"accident_id": locked.pk, "accident_no": locked.accident_no, "status": to},
            actor=actor,
        )
    return locked


def attach_accident_files(
    *, actor: Any, accident: EnfAccident, file_ids: list[Any], request: Any = None
) -> None:
    """Add photos or papers while the accident is still open. Append-only."""
    _require_permission(actor, RECORD_ACCIDENT)
    with transaction.atomic():
        locked = EnfAccident.objects.select_for_update().get(pk=accident.pk)
        if locked.is_closed:
            raise BusinessRuleError.from_code("ACCIDENT_CLOSED")
        for file_id in dict.fromkeys(file_ids):
            _add_accident_file(actor, locked, file_id, request)
