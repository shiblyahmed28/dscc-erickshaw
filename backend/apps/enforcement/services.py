"""Enforcement services (W10.1, X1.3): file cases, attach evidence, impose and settle fines, and
follow the fine's money (paid, reversed, refunded)."""

from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.core import audit, events, numbering
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.messages import message_pair
from apps.core.models import File
from apps.finance import invoices
from apps.finance.enums import FeeCode, InvoiceKind, InvoiceStatus
from apps.finance.models import Invoice
from apps.fleet import selectors as fleet_selectors
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
from apps.iam import selectors as iam_selectors
from apps.iam.enums import ScopeType
from apps.person.models import DriverProfile, Person
from apps.police.models import PoliceDivision

from . import offences
from .enums import AccidentStatus, CaseStatus, SubjectType
from .models import EnfAccident, EnfCase, EnfEvidence, EnfOffenceType

RECORD_VIOLATION = "violation.record"
RECORD_ACCIDENT = "accident.record"


def _require_permission(actor: Any, code: str) -> None:
    if not (iam_selectors.is_super_admin(actor) or iam_selectors.effective_access(actor).has(code)):
        bn, en = "অনুমতি নেই।", "Permission required."
        raise BusinessRuleError("PERMISSION_REQUIRED", bn, en, status=403)


def _require_area(actor: Any, code: str, division_id: Any, zone_id: Any = None) -> None:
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


def _vehicle_links(vehicle: Any) -> tuple[Any, Any, Any]:
    """(registration, application, owner) of a vehicle case: the live registration, else the
    latest; with none, the vehicle's open application (else its latest) so the case still has a
    zone; the fine payer is the current owner, else the registration's owner."""
    from apps.workflow.enums import TERMINAL_STATES
    from apps.workflow.models import Application

    registration = (
        vehicle.registrations.filter(status__in=LIVE_REGISTRATION_STATUSES).first()
        or vehicle.registrations.order_by("-created_at").first()
    )
    application = None
    if registration is None:
        apps_of_vehicle = Application.objects.filter(vehicle=vehicle).order_by("-created_at")
        application = (
            apps_of_vehicle.exclude(state__in=TERMINAL_STATES).first() or apps_of_vehicle.first()
        )
    held = fleet_selectors.current_owner(vehicle)
    owner = held.person if held else (registration.owner_person if registration else None)
    return registration, application, owner


def file_case(
    *,
    actor: Any,
    offence_code: str,
    subject_type: str,
    subject_id: Any,
    police_division_id: Any,
    evidence_file_ids: list[Any] | None = None,
    resolution_note: str = "",
    request: Any = None,
) -> EnfCase:
    """File a Rule 19 case: create the case, attach evidence, issue its FINE invoice.

    The fine comes from the offence's version in effect today (the repeat amount for the same
    offence against the same subject within ``ENF_REPEAT_WINDOW_DAYS``); the FINE fee row gives
    the payee (treasury), Tax and whether VAT may apply. The invoice is built complete once and
    never rewritten (X1.3). A vehicle case's invoice carries the registration, so the fine counts
    in that zone's revenue and arrears.

    Idempotency: the API passes a retry key (``idempotency.run_once``).
    """
    evidence_file_ids = evidence_file_ids or []
    offence = _get_offence(offence_code)
    _require_permission(actor, RECORD_VIOLATION)

    registration = None
    application = None
    driver_profile = None
    owner_person = None
    if subject_type == SubjectType.VEHICLE:
        from apps.fleet.models import Vehicle

        try:
            vehicle = Vehicle.objects.get(pk=subject_id)
        except Vehicle.DoesNotExist as exc:
            raise BusinessRuleError.from_code("VEHICLE_NOT_FOUND") from exc
        registration, application, owner_person = _vehicle_links(vehicle)
    elif subject_type == SubjectType.DRIVER:
        try:
            driver_profile = DriverProfile.objects.get(pk=subject_id)
        except DriverProfile.DoesNotExist as exc:
            raise BusinessRuleError.from_code("DRIVER_NOT_FOUND") from exc
        owner_person = driver_profile.person
    elif subject_type == SubjectType.OWNER:
        try:
            owner_person = Person.objects.get(pk=subject_id)
        except Person.DoesNotExist as exc:
            raise BusinessRuleError.from_code("OWNER_NOT_FOUND") from exc
    else:
        raise BusinessRuleError.from_code("SUBJECT_TYPE_INVALID")

    zone_id = (
        registration.op_zone_id
        if registration
        else (application.op_zone_id if application else None)
    )
    _require_area(actor, RECORD_VIOLATION, police_division_id, zone_id)

    with transaction.atomic():
        # one filing of an offence at a time: two cases filed together against the same subject
        # must not both count as the first (repeat amount)
        if (
            not EnfOffenceType.objects.select_for_update()
            .filter(pk=offence.pk, is_active=True)
            .exists()
        ):  # taken out of use while this filing waited
            raise BusinessRuleError.from_code("OFFENCE_NOT_FOUND", code=offence_code)
        quote = offences.fine_for(offence=offence, subject_type=subject_type, subject_id=subject_id)
        case_no = numbering.case_no(timezone.localdate().year)
        case = EnfCase(
            case_no=case_no,
            offence_type=offence,
            offence_fine=quote.version,
            is_repeat=quote.is_repeat,
            subject_type=subject_type,
            subject_id=subject_id,
            registration=registration,
            application=application,
            driver_profile=driver_profile,
            owner_person=owner_person,
            police_division_id=police_division_id,
            status=CaseStatus.FILED,
            fine_amount=quote.amount,
            filed_by=actor,
            resolution_note=resolution_note[:300],
        )
        case.stamp(actor)
        case.save()

        for file_id in evidence_file_ids:
            _add_evidence(actor, case, file_id, request)

        invoice = invoices.create_invoice(
            actor=actor,
            kind=InvoiceKind.FINE,
            lines=[(FeeCode.FINE, 1)],
            payer_person=owner_person,
            registration=registration,  # zone revenue and arrears (never the application:
            case_id=case.pk,  # its own flows would cancel or count the fine)
            unit_amounts={FeeCode.FINE: quote.amount},
            vat_off=() if quote.version.vat_applicable else (FeeCode.FINE,),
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
                "subject_type": subject_type,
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


def record_accident(
    *,
    actor: Any,
    vehicle_id: Any | None = None,
    driver_profile_id: Any | None = None,
    owner_person_id: Any | None = None,
    police_division_id: Any,
    accident_date,
    location_bn: str,
    location_en: str,
    description_bn: str = "",
    description_en: str = "",
    request: Any = None,
) -> EnfAccident:
    """Record a traffic accident (Rule 18): create the accident, audit, and notify DSCC."""
    _require_permission(actor, RECORD_ACCIDENT)

    # resolve subject to concrete FKs
    vehicle = None
    driver_profile = None
    owner_person = None
    if vehicle_id:
        from apps.fleet.models import Vehicle

        try:
            vehicle = Vehicle.objects.get(pk=vehicle_id)
        except Vehicle.DoesNotExist as exc:
            raise BusinessRuleError.from_code("VEHICLE_NOT_FOUND") from exc
    if driver_profile_id:
        try:
            driver_profile = DriverProfile.objects.get(pk=driver_profile_id)
        except DriverProfile.DoesNotExist as exc:
            raise BusinessRuleError.from_code("DRIVER_NOT_FOUND") from exc
    if owner_person_id:
        try:
            owner_person = Person.objects.get(pk=owner_person_id)
        except Person.DoesNotExist as exc:
            raise BusinessRuleError.from_code("OWNER_NOT_FOUND") from exc

    _require_area(
        actor, RECORD_ACCIDENT, police_division_id, vehicle.op_zone_id if vehicle else None
    )
    if vehicle is None and driver_profile is None and owner_person is None:
        raise BusinessRuleError.from_code("ACCIDENT_SUBJECT_REQUIRED")
    if accident_date > timezone.localdate():
        raise BusinessRuleError.from_code("ACCIDENT_DATE_IN_FUTURE")
    if owner_person is None and vehicle is not None:
        held = fleet_selectors.current_owner(vehicle, accident_date)
        owner_person = held.person if held else None

    with transaction.atomic():
        accident_no = numbering.accident_no(timezone.localdate().year)
        accident = EnfAccident(
            accident_no=accident_no,
            vehicle=vehicle,
            driver_profile=driver_profile,
            owner_person=owner_person,
            police_division_id=police_division_id,
            accident_date=accident_date,
            location_bn=location_bn,
            location_en=location_en,
            description_bn=description_bn[:500],
            description_en=description_en[:500],
            status=AccidentStatus.FILED,
            reported_by=actor,
        )
        accident.stamp(actor)
        accident.save()

        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="enforcement.accident",
            entity_id=accident.pk,
            after={
                "accident_no": accident_no,
                "vehicle_id": str(vehicle_id) if vehicle_id else None,
                "driver_profile_id": str(driver_profile_id) if driver_profile_id else None,
                "owner_person_id": str(owner_person_id) if owner_person_id else None,
                "accident_date": str(accident_date),
            },
            request=request,
        )
        events.emit(
            "accident.recorded",
            payload={
                "accident_id": accident.pk,
                "accident_no": accident_no,
                "vehicle_id": str(vehicle_id) if vehicle_id else None,
                "accident_date": str(accident_date),
            },
            actor=actor,
        )
    return accident
