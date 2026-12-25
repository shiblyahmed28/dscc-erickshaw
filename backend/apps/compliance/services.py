"""Compliance write paths (AGENTS.md hard rules 4-6): checklists, inspections, certificates.

An inspection is opened, its results recorded, then completed. The outcome is computed here and
never taken from the client: a measured item fails above its limit (read from the regulatory rules
when the inspection is completed and stored on the result), and an inspection passes only when every
mandatory item passes. A PASS creates a certificate waiting for the Traffic Division; it becomes
valid only on countersignature.
"""

import calendar
import logging
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, events, numbering, rules, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import File
from apps.core.permissions import is_super_admin
from apps.finance import invoices
from apps.finance.enums import InvoiceKind, InvoiceStatus
from apps.fleet import chassis_policy
from apps.fleet import selectors as fleet_selectors
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES
from apps.fleet.models import Registration, Vehicle
from apps.iam.selectors import effective_access, has_permission

from . import documents, selectors, serials
from .enums import CertStatus, CycleStatus, InspectionKind, InspectionResultCode
from .models import (
    AnnualCycle,
    Checklist,
    ChecklistItem,
    FitnessCertificate,
    Inspection,
    InspectionCentre,
    InspectionResult,
)

logger = logging.getLogger(__name__)


def add_months(day: date, months: int) -> date:
    index = day.month - 1 + months
    year, month = day.year + index // 12, index % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def validity_end(issued_on: date) -> date:
    """``issued_on`` + FITNESS_VALIDITY_MONTHS minus 1 day (the Police setting in effect on the
    issue date, W6.2)."""
    months = int(settings_store.get_value("FITNESS_VALIDITY_MONTHS", issued_on))
    return add_months(issued_on, months) - timedelta(days=1)


def _snapshot(insp: Inspection) -> dict[str, Any]:
    return {
        "inspection_no": insp.inspection_no,
        "kind": insp.kind,
        "result": insp.result,
        "vehicle": str(insp.vehicle_id),
        "application": str(insp.application_id) if insp.application_id else None,
    }


# ---------------------------------------------------------------- inspections


def start_inspection(
    *,
    actor: Any,
    vehicle: Vehicle,
    kind: str = InspectionKind.INITIAL,
    application_id: Any = None,
    centre: InspectionCentre | None = None,
) -> Inspection:
    """Open an inspection with the checklist version in effect today."""
    if kind not in InspectionKind.values:
        raise BusinessRuleError.from_code("INSPECTION_ITEM_UNKNOWN")
    checklist = selectors.current_checklist()
    if checklist is None:
        raise BusinessRuleError.from_code("INSPECTION_NO_CHECKLIST")
    centre = centre or InspectionCentre.objects.filter(is_active=True).order_by("name_en").first()
    if centre is None:
        raise BusinessRuleError.from_code("INSPECTION_NO_CENTRE")
    with transaction.atomic():
        Vehicle.objects.select_for_update().get(pk=vehicle.pk)
        if Inspection.objects.filter(vehicle=vehicle, completed_at__isnull=True).exists():
            raise ConflictError.from_code("INSPECTION_ALREADY_OPEN")
        if application_id is not None:
            application_type = _check_application_of_vehicle(vehicle, application_id)
            if _application_failed(application_id):
                # say why: with re-inspection off or used up, a new booking is refused too
                check_reinspection_allowed(vehicle, application_id)
                # the chain only reopens when the police confirm the new booking (W6.2)
                raise BusinessRuleError.from_code("REINSPECTION_BOOKING_REQUIRED")
            if application_type == "FITNESS_RENEWAL":
                _check_registration_still_live(vehicle)
            if application_type == "FITNESS_RENEWAL" and kind == InspectionKind.INITIAL:
                kind = InspectionKind.ANNUAL  # the yearly inspection of a registered vehicle
            if kind != InspectionKind.REINSPECTION and _reinspection_needed(
                vehicle, application_id
            ):
                kind = InspectionKind.REINSPECTION  # after a failure the Police limits apply
        if kind == InspectionKind.REINSPECTION:
            if not _reinspection_needed(vehicle, application_id):
                raise BusinessRuleError.from_code("REINSPECTION_NOT_NEEDED")
            check_reinspection_allowed(vehicle, application_id)
        insp = Inspection(
            inspection_no=numbering.inspection_no(timezone.localdate().year),
            vehicle=vehicle,
            centre=centre,
            inspector=actor,
            checklist=checklist,
            kind=kind,
            application_id=application_id,
        )
        insp.invoice = _fitness_invoice(actor, vehicle, kind, application_id)
        insp.stamp(actor)
        insp.save()
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="compliance.inspection",
            entity_id=insp.pk,
            after=_snapshot(insp),
        )
        if application_id is not None:
            from apps.police import services as police_services

            police_services.mark_inspected(actor=actor, application_id=application_id)
    return insp


def _application_failed(application_id: Any) -> bool:
    from django.apps import apps

    return (
        apps.get_model("workflow", "Application")
        .objects.filter(pk=application_id, state="FITNESS_FAILED")
        .exists()
    )


def _check_application_of_vehicle(vehicle: Vehicle, application_id: Any) -> str:
    """The application an inspection is linked to must be this vehicle's own. Returns its type."""
    from django.apps import apps

    kind = (
        apps.get_model("workflow", "Application")
        .objects.filter(pk=application_id, vehicle_id=vehicle.pk)
        .values_list("type", flat=True)
        .first()
    )
    if kind is None:
        raise BusinessRuleError.from_code("INSPECTION_APPLICATION_MISMATCH")
    return str(kind)


def _check_registration_still_live(vehicle: Vehicle) -> None:
    """A renewal paid before the registration was cancelled or expired is not inspected."""
    registrations = Registration.objects.filter(vehicle=vehicle)
    live = registrations.filter(status__in=LIVE_REGISTRATION_STATUSES)
    if registrations.exists() and not live.exists():
        raise BusinessRuleError.from_code("REGISTRATION_NOT_LIVE")


def _fitness_invoice(actor: Any, vehicle: Vehicle, kind: str, application_id: Any = None) -> Any:
    """The FITNESS invoice of a new inspection, payable by the vehicle's current owner. None when
    the fee is not active; a re-inspection of the same application is not billed again. An
    application whose fitness-fee stage already raised the fee (W5.1) uses that invoice."""
    if not invoices.billable("FITNESS"):
        return None
    if kind == InspectionKind.REINSPECTION and not settings_store.get_value(
        "REINSPECTION_FEE_AGAIN"
    ):
        return None  # the first fee covers the re-inspection (Police setting)
    if application_id is not None and kind != InspectionKind.REINSPECTION:
        from apps.finance.enums import InvoiceStatus
        from apps.finance.models import Invoice

        raised = (
            Invoice.objects.filter(
                application_id=application_id,
                lines__code="FITNESS",
                status__in=(InvoiceStatus.UNPAID, InvoiceStatus.PARTIAL, InvoiceStatus.PAID),
            )
            .order_by("-created_at")
            .first()
        )
        if raised is not None:
            return raised
    owner = fleet_selectors.current_owner(vehicle)
    registration = Registration.objects.filter(
        vehicle=vehicle, status__in=LIVE_REGISTRATION_STATUSES
    ).first()
    return invoices.create_invoice(
        actor=actor,
        kind=InvoiceKind.FITNESS,
        lines=[("FITNESS", 1)],
        payer_person=owner.person if owner else None,
        registration=registration,
        due_date=timezone.localdate(),
    )


def reinspections_used(vehicle: Any, application_id: Any) -> int:
    """How many re-inspections this application (or, without one, this vehicle) already had."""
    vehicle_id: Any = getattr(vehicle, "pk", vehicle)
    return Inspection.objects.filter(
        vehicle_id=vehicle_id, application_id=application_id, kind=InspectionKind.REINSPECTION
    ).count()


def check_reinspection_allowed(vehicle: Any, application_id: Any) -> None:
    """The Police settings: re-inspection after a failure is off by default, then limited."""
    if not settings_store.get_value("REINSPECTION_ALLOWED"):
        raise BusinessRuleError.from_code("REINSPECTION_NOT_ALLOWED")
    maximum = int(settings_store.get_value("REINSPECTION_MAX"))
    if reinspections_used(vehicle, application_id) >= maximum:
        raise BusinessRuleError.from_code("REINSPECTION_LIMIT", max=maximum)


def reinspection_block(inspection: Inspection) -> BusinessRuleError | None:
    """Why a re-inspection after this one would be refused right now, or None. The screens show
    the reason instead of a button that cannot work."""
    if inspection.application_id is None and not _reinspection_needed(inspection.vehicle, None):
        return BusinessRuleError.from_code("REINSPECTION_NOT_NEEDED")
    try:
        check_reinspection_allowed(inspection.vehicle_id, inspection.application_id)
    except BusinessRuleError as refused:
        return refused
    if inspection.application_id and _application_failed(inspection.application_id):
        return BusinessRuleError.from_code("REINSPECTION_BOOKING_REQUIRED")
    return None


def reinspection_left(vehicle: Any, application_id: Any) -> int:
    """Re-inspections still allowed (0 when the setting is off)."""
    if not settings_store.get_value("REINSPECTION_ALLOWED"):
        return 0
    return max(
        0,
        int(settings_store.get_value("REINSPECTION_MAX"))
        - reinspections_used(vehicle, application_id),
    )


def _reinspection_needed(vehicle: Vehicle, application_id: Any) -> bool:
    """The last inspection failed or was flagged (refused countersignature). With an application
    only its own inspections count: a failure of an earlier year or application never turns a new
    application's first inspection into a re-inspection (W6.3)."""
    done = Inspection.objects.filter(vehicle=vehicle, completed_at__isnull=False)
    if application_id is not None:
        done = done.filter(application_id=application_id)
    last = done.order_by("-completed_at").first()
    return bool(last and (last.result == InspectionResultCode.FAIL or last.needs_reinspection))


def request_reinspection(
    *, actor: Any, previous: Inspection, centre: InspectionCentre | None = None
) -> Inspection:
    """Open a re-inspection of the vehicle of a failed or refused inspection (same application)."""
    return start_inspection(
        actor=actor,
        vehicle=previous.vehicle,
        kind=InspectionKind.REINSPECTION,
        application_id=previous.application_id,
        centre=centre,
    )


VERIFICATION_KEYS = ("documents", "nid", "chassis")


def record_verification(
    *,
    actor: Any,
    inspection: Inspection,
    verification: Mapping[str, Any] | None = None,
    serial_matches: Mapping[str, Any] | None = None,
    notes: str | None = None,
) -> Inspection:
    """The inspector's three ticks (documents, NID, chassis match), whether each part number
    matches (X5.4) and notes, until completion."""
    with transaction.atomic():
        insp = Inspection.objects.select_for_update().get(pk=inspection.pk)
        _is_open(insp)
        before = {"verification": dict(insp.verification), "notes": bool(insp.notes)}
        if verification is not None:
            unknown = set(verification) - set(VERIFICATION_KEYS)
            if unknown:
                raise BusinessRuleError.from_code("validation")
            insp.verification = {
                **insp.verification,
                **{k: bool(v) for k, v in verification.items()},
            }
        if serial_matches is not None:
            expected = {row["key"] for row in serials.checks(insp)}
            if set(serial_matches) - expected:
                raise BusinessRuleError.from_code("validation")
            answers = dict(insp.verification.get(serials.VERIFICATION_KEY) or {})
            answers.update({k: bool(v) for k, v in serial_matches.items()})
            insp.verification = {**insp.verification, serials.VERIFICATION_KEY: answers}
        if notes is not None:
            insp.notes = notes.strip()[:2000]
        insp.stamp(actor)
        insp.save(update_fields=["verification", "notes", "updated_at", "updated_by"])
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="compliance.inspection",
            entity_id=insp.pk,
            before=before,
            after={"verification": dict(insp.verification), "notes": bool(insp.notes)},
        )
    return insp


def verification_complete(insp: Inspection) -> bool:
    return all(insp.verification.get(k) is True for k in VERIFICATION_KEYS)


def _is_open(insp: Inspection) -> None:
    if insp.completed_at is not None:
        raise BusinessRuleError.from_code("INSPECTION_NOT_OPEN")


def _result_photo(actor: Any, insp: Inspection, item: ChecklistItem, value: Any) -> Any:
    """The photo of one result as a File. The API sends its id (a UUID): it must be an image the
    inspector uploaded, or the photo already stored on this result (a second save keeps it)."""
    if value in (None, ""):
        return None
    pk = value.pk if isinstance(value, File) else value
    stored = InspectionResult.objects.filter(inspection=insp, item=item, photo_file_id=pk).first()
    if stored is not None:
        return stored.photo_file
    photo = File.objects.filter(pk=pk, uploaded_by=actor, mime_type__startswith="image/").first()
    if photo is None:
        raise BusinessRuleError.from_code("FILE_NOT_FOUND")
    return photo


def record_results(
    *, actor: Any, inspection: Inspection, results: Sequence[Mapping[str, Any]]
) -> Inspection:
    """Store the inspector's entries (``item`` code, ``passed``, ``measured_value``, ``remarks``,
    ``photo_file``). May be called again to correct entries until the inspection is completed."""
    with transaction.atomic():
        insp = Inspection.objects.select_for_update().get(pk=inspection.pk)
        _is_open(insp)
        items = {i.code: i for i in insp.checklist.items.all()}
        for entry in results:
            item = items.get(str(entry.get("item", "")))
            if item is None:
                raise BusinessRuleError.from_code("INSPECTION_ITEM_UNKNOWN")
            measured = entry.get("measured_value")
            if item.measure_unit and measured in (None, ""):
                raise BusinessRuleError.from_code("INSPECTION_VALUE_REQUIRED", item=item.name_en)
            photo = _result_photo(actor, insp, item, entry.get("photo_file"))
            InspectionResult.objects.update_or_create(
                inspection=insp,
                item=item,
                defaults={
                    "passed": bool(entry.get("passed"))
                    if entry.get("passed") is not None
                    else None,
                    "measured_value": Decimal(str(measured))
                    if measured not in (None, "")
                    else None,
                    "remarks": str(entry.get("remarks", ""))[:300],
                    "photo_file": photo,
                    "created_by": actor,
                    "updated_by": actor,
                },
            )
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="compliance.inspection",
            entity_id=insp.pk,
            after={"results_recorded": len(results)},
        )
    return insp


def evaluate(item: ChecklistItem, result: InspectionResult | None, on: date) -> tuple[bool, Any]:
    """(passed, limit) for one item. A measured item fails above its limit whatever the inspector
    ticked; an optional item without a result is not failed."""
    limit = Decimal(str(rules.get(item.limit_rule, on))) if item.limit_rule else None
    if result is None or result.passed is None:
        return (not item.is_mandatory, limit)
    passed = bool(result.passed)
    if item.measure_unit and result.measured_value is not None and limit is not None:
        passed = passed and result.measured_value <= limit
    return passed, limit


@chassis_policy.pinned()  # X16: one reading of the switches for the whole completion
def complete_inspection(*, actor: Any, inspection: Inspection) -> Inspection:
    """Compute the result. PASS → certificate waiting for countersignature; FAIL → defect notice."""
    with transaction.atomic():
        insp = (
            Inspection.objects.select_for_update().select_related("vehicle").get(pk=inspection.pk)
        )
        _is_open(insp)
        today = timezone.localdate()
        if (
            rules.bool_("FITNESS_FEE_BEFORE_INSPECTION", today)
            and insp.invoice is not None
            and insp.invoice.status != InvoiceStatus.PAID
        ):
            raise BusinessRuleError.from_code("FITNESS_FEE_UNPAID")
        by_item = {r.item_id: r for r in insp.results.all()}
        missing = [
            i.name_en
            for i in insp.checklist.items.all()
            if i.is_mandatory and (by_item.get(i.pk) is None or by_item[i.pk].passed is None)
        ]
        if missing:
            raise BusinessRuleError.from_code("INSPECTION_INCOMPLETE", items=", ".join(missing))
        failed: list[str] = []
        for item in insp.checklist.items.all():
            res = by_item.get(item.pk)
            passed, limit = evaluate(item, res, today)
            if res is not None:
                res.passed = passed
                res.limit_value = limit
                res.updated_by = actor
                res.save(update_fields=["passed", "limit_value", "updated_by", "updated_at"])
            if (res is not None and not passed) or (not passed and item.is_mandatory):
                failed.append(item.name_en)
        # X5.4: a part that does not match fails the inspection (X16: while the switch is on)
        parts = serials.required(insp)
        mismatched = [row for row in parts if row["matches"] is False]
        failed += [f"{row['label_en']} does not match the record" for row in mismatched]
        # X13.2: a chassis that has a chip needs the chip check; a failed one fails the inspection
        # (the chassis was frozen and the alert raised when the chip was tapped)
        from apps.tags import chips

        chip = chips.inspection_state(insp)
        chip_failed = chip["required"] and chips.failed_in(insp)
        if chip_failed:
            failed.append("Chassis chip check failed")
        if not failed and insp.application_id is not None and not verification_complete(insp):
            raise BusinessRuleError.from_code("INSPECTION_VERIFICATION_REQUIRED")
        # a pass needs every recorded part number answered; a failure needs none (as the ticks)
        unanswered = [row for row in parts if row["matches"] is None]
        if not failed and unanswered:
            raise BusinessRuleError.from_code(
                "INSPECTION_SERIALS_REQUIRED",
                missing_bn=", ".join(row["label_bn"] for row in unanswered),
                missing_en=", ".join(row["label_en"] for row in unanswered),
            )
        if not failed and chip["required"] and not chips.passed_in(insp):
            raise BusinessRuleError.from_code("INSPECTION_CHIP_REQUIRED")
        insp.result = InspectionResultCode.FAIL if failed else InspectionResultCode.PASS
        insp.completed_at = timezone.now()
        insp.defects_summary = ", ".join(failed)
        insp.needs_reinspection = bool(failed)
        insp.stamp(actor)
        insp.save()
        events.emit("fitness.inspected", payload=_snapshot(insp), actor=actor)
        if mismatched:
            chassis = serials.chassis_of(insp)
            events.emit(
                "chassis.mismatch",
                payload={
                    "chassis": str(chassis.pk) if chassis else "",
                    "inspection": str(insp.pk),
                    "inspection_no": insp.inspection_no,
                    "parts": [row["key"] for row in mismatched],
                },
                actor=actor,
            )
        if failed:
            insp.defect_file = documents.render_defect_notice(insp, actor=actor)
            insp.save(update_fields=["defect_file", "updated_at"])
            events.emit("fitness.failed", payload=_snapshot(insp), actor=actor)
        else:
            cert = FitnessCertificate(
                cert_no=numbering.fitness_cert_no(today.year),
                vehicle=insp.vehicle,
                inspection=insp,
                fee_status="PAID"
                if insp.invoice is None or insp.invoice.status == InvoiceStatus.PAID
                else "PENDING",
            )
            cert.stamp(actor)
            cert.save()
            cert.file = documents.render_certificate(cert, actor=actor)
            cert.save(update_fields=["file", "updated_at"])
            events.emit("fitness.passed", payload=_snapshot(insp), actor=actor)
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="compliance.inspection",
            entity_id=insp.pk,
            after=_snapshot(insp),
        )
    return insp


# ---------------------------------------------------------------- certificates


def _refresh_cycles(vehicle_id: Any) -> None:
    """A certificate changed: the vehicle's renewal cycles may become COMPLIANT or OVERDUE."""
    from . import cycles  # cycles imports this module

    for reg in Registration.objects.filter(
        vehicle_id=vehicle_id, status__in=LIVE_REGISTRATION_STATUSES
    ):
        cycles.recompute_registration(registration=reg)


def _lock_cert(cert: FitnessCertificate) -> FitnessCertificate:
    return (
        FitnessCertificate.objects.select_for_update().select_related("inspection").get(pk=cert.pk)
    )


def _application_division(insp: Inspection) -> Any:
    """The police division of the inspection's application (compliance does not import workflow)."""
    if insp.application_id is None:
        return None
    from django.apps import apps

    return (
        apps.get_model("workflow", "Application")
        .objects.filter(pk=insp.application_id)
        .values_list("police_division_id", flat=True)
        .first()
    )


_SIMULATING: ContextVar[bool] = ContextVar("countersign_simulation", default=False)


@contextmanager
def simulated_countersign() -> Iterator[None]:
    """Used only by ``workflow.simulation`` (``make simulate-application`` and the tests): one
    administrator plays inspector and countersigner. The Police settings are not touched; the
    rules are skipped for the calls made inside this block and nowhere else."""
    token = _SIMULATING.set(True)
    try:
        yield
    finally:
        _SIMULATING.reset(token)


def check_countersign_rules(actor: Any, insp: Inspection) -> None:
    """Police settings: the inspector may countersign only when allowed, and the countersigner must
    belong to the division the inspection was booked in (an all-division scope always does). The
    super administrator is exempt from both rules."""
    if _SIMULATING.get() or is_super_admin(actor):
        return  # the super administrator acts on everything (ADR-W-025, ADR-W-029)
    if insp.inspector_id == getattr(actor, "pk", None) and not settings_store.get_value(
        "COUNTERSIGN_SAME_OFFICER_ALLOWED"
    ):
        raise BusinessRuleError.from_code("COUNTERSIGN_SAME_OFFICER")
    if not settings_store.get_value("COUNTERSIGN_SAME_DIVISION_ONLY"):
        return
    division = _application_division(insp)
    if division is None:
        return
    scopes = effective_access(actor).scopes_for("fitness.countersign")
    for scope in scopes:
        if scope.type == "ALL" or (
            scope.type == "POLICE_DIVISION" and str(division) in {str(i) for i in scope.ids}
        ):
            return
    raise BusinessRuleError.from_code("COUNTERSIGN_OTHER_DIVISION")


def countersign_certificate(*, actor: Any, certificate: FitnessCertificate) -> FitnessCertificate:
    """Traffic Division countersignature: the certificate becomes valid from today."""
    if not has_permission(actor, "fitness.countersign"):
        raise BusinessRuleError.from_code("COUNTERSIGN_NOT_ALLOWED")
    with transaction.atomic():
        cert = _lock_cert(certificate)
        if cert.status != CertStatus.PENDING_COUNTERSIGN:
            raise BusinessRuleError.from_code("CERT_NOT_PENDING")
        check_countersign_rules(actor, cert.inspection)
        today = timezone.localdate()
        cert.status = CertStatus.VALID
        cert.issued_on = today
        cert.valid_until = validity_end(today)
        cert.countersigned_by = actor
        cert.countersigned_at = timezone.now()
        cert.stamp(actor)
        cert.save()
        try:
            with (
                transaction.atomic()
            ):  # a PDF problem never undoes the countersign (made again later)
                cert.file = documents.render_certificate(cert, actor=actor)
                cert.save(update_fields=["file", "updated_at"])
        except Exception:
            logger.exception("Form-4 of certificate %s could not be made", cert.pk)
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="compliance.fitness_certificate",
            entity_id=cert.pk,
            before={"status": CertStatus.PENDING_COUNTERSIGN},
            after={"status": cert.status, "valid_until": cert.valid_until.isoformat()},
        )
        events.emit(
            "fitness.countersigned",
            payload={
                "certificate": str(cert.pk),
                "cert_no": cert.cert_no,
                **_snapshot(cert.inspection),
            },
            actor=actor,
        )
        _refresh_cycles(cert.vehicle_id)
    return cert


def refuse_countersign(
    *, actor: Any, certificate: FitnessCertificate, reason: str
) -> FitnessCertificate:
    """Refusal: the certificate is revoked and the inspection flagged for re-inspection."""
    if not has_permission(actor, "fitness.countersign"):
        raise BusinessRuleError.from_code("COUNTERSIGN_NOT_ALLOWED")
    if not reason.strip():
        raise BusinessRuleError.from_code("CERT_REASON_REQUIRED")
    with transaction.atomic():
        cert = _lock_cert(certificate)
        if cert.status != CertStatus.PENDING_COUNTERSIGN:
            raise BusinessRuleError.from_code("CERT_NOT_PENDING")
        cert.refusal_reason = reason.strip()
        _revoke(cert, actor, reason.strip(), "fitness.refused")
    return cert


def revoke_certificate(
    *, actor: Any, certificate: FitnessCertificate, reason: str
) -> FitnessCertificate:
    """Revoke a pending or valid certificate (also called by enforcement, P6.2)."""
    if not has_permission(actor, "fitness.countersign"):
        raise BusinessRuleError.from_code("COUNTERSIGN_NOT_ALLOWED")
    if not reason.strip():
        raise BusinessRuleError.from_code("CERT_REASON_REQUIRED")
    with transaction.atomic():
        cert = _lock_cert(certificate)
        if cert.status not in (CertStatus.PENDING_COUNTERSIGN, CertStatus.VALID):
            raise BusinessRuleError.from_code("CERT_NOT_REVOCABLE")
        _revoke(cert, actor, reason.strip(), "fitness.revoked")
    return cert


def _revoke(cert: FitnessCertificate, actor: Any, reason: str, event: str) -> None:
    before = cert.status
    cert.status = CertStatus.REVOKED
    cert.revoked_at = timezone.now()
    cert.revoked_by = actor
    cert.revoke_reason = reason
    cert.stamp(actor)
    cert.save()
    insp = cert.inspection
    insp.needs_reinspection = True
    insp.save(update_fields=["needs_reinspection", "updated_at"])
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="compliance.fitness_certificate",
        entity_id=cert.pk,
        before={"status": before},
        after={"status": cert.status, "reason": reason},
    )
    events.emit(
        event,
        payload={"certificate": str(cert.pk), "cert_no": cert.cert_no, **_snapshot(insp)},
        actor=actor,
    )
    if event == "fitness.refused":  # a refusal is also a revocation for subscribers
        events.emit("fitness.revoked", payload={"certificate": str(cert.pk)}, actor=actor)
    _refresh_cycles(cert.vehicle_id)


# ---------------------------------------------------------------- checklists


def create_checklist_version(
    *,
    actor: Any,
    version: str,
    effective_from: date,
    items: Sequence[Mapping[str, Any]],
    approved_ref: str = "",
) -> Checklist:
    """Publish a new checklist version; the previous one ends the day before. Inspections already
    started keep the version they were started with."""
    if not items or any(
        not i.get("code") or not i.get("name_bn") or not i.get("name_en") for i in items
    ):
        raise BusinessRuleError.from_code("CHECKLIST_ITEMS_INVALID")
    codes = [str(i["code"]) for i in items]
    for code in codes:
        if codes.count(code) > 1:
            raise BusinessRuleError.from_code("CHECKLIST_DUPLICATE_CODE", code=code)
    missing = [c for c in documents.FORM4_ITEM_CODES if c not in codes]
    if missing:  # Form-4 certifies these five; a checklist without them cannot back it
        raise BusinessRuleError.from_code("CHECKLIST_FORM4_ITEMS", codes=", ".join(missing))
    from apps.core.rule_schemas import SCHEMAS

    for i in items:
        rule = str(i.get("limit_rule") or "")
        if rule and rule not in SCHEMAS:
            raise BusinessRuleError.from_code("CHECKLIST_LIMIT_RULE_UNKNOWN", rule=rule)
    with transaction.atomic():
        if Checklist.objects.filter(version=version).exists():
            raise ConflictError.from_code("CHECKLIST_VERSION_EXISTS")
        newest = Checklist.objects.filter(effective_to__isnull=True).first()
        if newest is not None and effective_from <= newest.effective_from:
            raise BusinessRuleError.from_code("CHECKLIST_DATE_ORDER")
        for old in Checklist.objects.select_for_update().filter(effective_to__isnull=True):
            old.effective_to = effective_from
            old.stamp(actor)
            old.save(update_fields=["effective_to", "updated_at", "updated_by"])
        checklist = Checklist(
            version=version, effective_from=effective_from, approved_ref=approved_ref
        )
        checklist.stamp(actor)
        checklist.save()
        for order, data in enumerate(items, 1):
            item = ChecklistItem(
                checklist=checklist,
                code=str(data["code"]),
                name_bn=str(data["name_bn"]),
                name_en=str(data["name_en"]),
                criteria_bn=str(data.get("criteria_bn", "")),
                criteria_en=str(data.get("criteria_en", "")),
                is_mandatory=bool(data.get("is_mandatory", True)),
                sort_order=int(data.get("sort_order", order)),
                measure_unit=str(data.get("measure_unit", "")),
                limit_rule=str(data.get("limit_rule", "")),
            )
            item.stamp(actor)
            item.save()
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="compliance.checklist",
            entity_id=checklist.pk,
            after={"version": version, "items": len(items)},
        )
    return checklist


# ---------------------------------------------------------------- annual cycles


def create_first_cycle(*, actor: Any, registration: Any) -> AnnualCycle:
    """Cycle 1 of a new registration (later cycles: P4.1). It is covered by the registration fee and
    the initial fitness, so it is COMPLIANT when a certificate is valid on ``period_start``."""
    start = registration.valid_from
    cert = selectors.valid_certificate(registration.vehicle_id, start)
    cycle = AnnualCycle(
        registration=registration,
        cycle_no=1,
        period_start=start,
        period_end=add_months(start, 12) - timedelta(days=1),
        fitness_certificate=cert,
        status=CycleStatus.COMPLIANT if cert else CycleStatus.OPEN,
    )
    cycle.stamp(actor)
    cycle.save()
    return cycle
