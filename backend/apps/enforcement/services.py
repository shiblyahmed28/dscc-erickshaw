"""Enforcement services (W10.1): file cases, attach evidence, impose and settle fines."""

from decimal import Decimal
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, events, numbering
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.messages import message_pair
from apps.core.models import File
from apps.finance import invoices
from apps.finance.enums import InvoiceKind, InvoiceStatus
from apps.finance.models import FeeType
from apps.fleet import selectors as fleet_selectors
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
from apps.iam import selectors as iam_selectors
from apps.iam.enums import ScopeType
from apps.person.models import DriverProfile, Person
from apps.police.models import PoliceDivision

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


def _fine_fee_type() -> FeeType:
    try:
        return FeeType.objects.get(code="FINE", is_active=True)
    except FeeType.DoesNotExist as exc:
        raise BusinessRuleError.from_code("FINE_FEE_NOT_CONFIGURED") from exc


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
    """File a Rule 19 case: create the case, attach evidence, issue a FINE invoice (GOB_TREASURY).

    Idempotency: the caller must pass a unique idempotency key in ``request.META`` (or rely on
    the API view); the same key repeated returns the existing case without creating a duplicate.
    """
    evidence_file_ids = evidence_file_ids or []
    offence = _get_offence(offence_code)
    _require_permission(actor, RECORD_VIOLATION)

    # resolve subject to concrete FKs
    registration = None
    driver_profile = None
    owner_person = None
    if subject_type == SubjectType.VEHICLE:
        from apps.fleet.models import Vehicle

        try:
            vehicle = Vehicle.objects.get(pk=subject_id)
        except Vehicle.DoesNotExist as exc:
            raise BusinessRuleError.from_code("VEHICLE_NOT_FOUND") from exc
        registration = (
            vehicle.registrations.filter(status__in=LIVE_REGISTRATION_STATUSES).first()
            or vehicle.registrations.first()
        )  # may be None
        held = fleet_selectors.current_owner(vehicle)
        owner_person = (
            held.person if held else (registration.owner_person if registration else None)
        )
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

    _require_area(
        actor,
        RECORD_VIOLATION,
        police_division_id,
        registration.op_zone_id if registration else None,
    )
    fine_amount = offence.fine_amount

    with transaction.atomic():
        case_no = numbering.case_no(timezone.localdate().year)
        case = EnfCase(
            case_no=case_no,
            offence_type=offence,
            subject_type=subject_type,
            subject_id=subject_id,
            registration=registration,
            driver_profile=driver_profile,
            owner_person=owner_person,
            police_division_id=police_division_id,
            status=CaseStatus.FILED,
            fine_amount=fine_amount,
            filed_by=actor,
            resolution_note=resolution_note[:300],
        )
        case.stamp(actor)
        case.save()

        # attach evidence
        for file_id in evidence_file_ids:
            _add_evidence(actor, case, file_id, request)

        # issue fine invoice payable to the treasury
        _fine_fee_type()  # validate FINE fee type exists
        invoice = invoices.create_invoice(
            actor=actor,
            kind=InvoiceKind.FINE,
            lines=[("FINE", 1)],
            payer_person=owner_person,
            case_id=case.pk,
            penalty=Decimal("0"),
            discount=Decimal("0"),
            note=f"Fine for case {case_no} ({offence.offence_code})",
            request=request,
        )
        # set the exact fine amount on the invoice (override tax-based total)
        invoice.subtotal = fine_amount
        invoice.vat_total = Decimal("0")
        invoice.tax_total = Decimal("0")
        invoice.total = fine_amount
        for line in invoice.lines.all():
            line.unit_amount = fine_amount
            line.line_total = fine_amount
            line.vat_amount = Decimal("0")
            line.tax_amount = Decimal("0")
            line.save(update_fields=["unit_amount", "line_total", "vat_amount", "tax_amount"])
        invoice.save(update_fields=["subtotal", "vat_total", "tax_total", "total"])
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
                "subject_type": subject_type,
                "fine_amount": str(fine_amount),
                "payee": "GOB_TREASURY",
            },
            request=request,
        )
        events.emit(
            "enforcement.case_filed",
            payload={
                "case_id": case.pk,
                "case_no": case_no,
                "offence_code": offence.offence_code,
                "fine_amount": str(fine_amount),
            },
            actor=actor,
        )
    return case


def settle_case(
    *,
    case: EnfCase,
    actor: Any,
    resolution_note: str = "",
    request: Any = None,
) -> EnfCase:
    """Mark a filed case as SETTLED (fine invoice remains payable until paid)."""
    _require_permission(actor, "case.manage")
    if case.is_closed:
        raise BusinessRuleError.from_code("CASE_ALREADY_CLOSED")
    with transaction.atomic():
        case.status = CaseStatus.SETTLED
        case.resolved_by = actor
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
            before={"status": CaseStatus.FILED},
            after={"status": CaseStatus.SETTLED},
            request=request,
        )
        events.emit(
            "enforcement.case_settled",
            payload={"case_id": case.pk, "case_no": case.case_no},
            actor=actor,
        )
    return case


def forward_to_court(
    *,
    case: EnfCase,
    actor: Any,
    resolution_note: str = "",
    request: Any = None,
) -> EnfCase:
    """Forward a filed case to court."""
    _require_permission(actor, "case.manage")
    if case.is_closed:
        raise BusinessRuleError.from_code("CASE_ALREADY_CLOSED")
    with transaction.atomic():
        case.status = CaseStatus.FORWARDED_TO_COURT
        case.resolved_by = actor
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
            before={"status": CaseStatus.FILED},
            after={"status": CaseStatus.FORWARDED_TO_COURT},
            request=request,
        )
        events.emit(
            "enforcement.case_forwarded",
            payload={"case_id": case.pk, "case_no": case.case_no},
            actor=actor,
        )
    return case


def withdraw_case(
    *,
    case: EnfCase,
    actor: Any,
    resolution_note: str = "",
    request: Any = None,
) -> EnfCase:
    """Withdraw a filed case (cancels the fine invoice)."""
    _require_permission(actor, "case.manage")
    if case.is_closed:
        raise BusinessRuleError.from_code("CASE_ALREADY_CLOSED")
    with transaction.atomic():
        case.status = CaseStatus.WITHDRAWN
        case.resolved_by = actor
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
        invoice = case.fine_invoice
        if invoice is not None and invoice.status not in (
            InvoiceStatus.PAID,
            InvoiceStatus.CANCELLED,
        ):
            invoices.cancel_invoice(invoice=invoice, actor=actor, reason="Case withdrawn")
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="enforcement.case",
            entity_id=case.pk,
            before={"status": CaseStatus.FILED},
            after={"status": CaseStatus.WITHDRAWN},
            request=request,
        )
        events.emit(
            "enforcement.case_withdrawn",
            payload={"case_id": case.pk, "case_no": case.case_no},
            actor=actor,
        )
    return case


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


def invoice_paid_hook(invoice: Any) -> None:
    """When a fine invoice is paid, mark its case SETTLED."""
    from .models import EnfCase

    if invoice.kind != InvoiceKind.FINE or not invoice.case_id:
        return
    try:
        case = EnfCase.objects.get(pk=invoice.case_id)
    except EnfCase.DoesNotExist:
        return
    if invoice.status == InvoiceStatus.PAID and not case.is_closed:
        from apps.core import audit as _audit
        from apps.core.enums import AuditAction as _AuditAction

        case.status = CaseStatus.SETTLED
        case.resolved_at = invoice.paid_at
        case.stamp(None)
        case.save(update_fields=["status", "resolved_at", "updated_at"])
        _audit.record(
            actor=None,
            action=_AuditAction.UPDATE,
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
