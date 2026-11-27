"""Registration lifecycle writes that need no other app: status changes with history and the
effects of a cancellation on the fleet records. Nothing is deleted (AGENTS.md rule 6): the
registration, its plate serial and its tokens stay as history, so a serial is never reused."""

from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, events
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError

from . import services
from .enums import LIVE_REGISTRATION_STATUSES, RegistrationStatus, VehicleStatus
from .models import Registration, RegistrationStatusHistory


def set_status(
    *, actor: Any, registration: Registration, to: str, reason: str, case_id: Any = None
) -> Registration:
    """Change the registration status and append the history row (caller holds the lock)."""
    before = registration.status
    registration.status = to
    registration.status_reason = reason
    registration.stamp(actor)
    registration.save()
    RegistrationStatusHistory.objects.create(
        registration=registration,
        from_status=before,
        to_status=to,
        reason=reason,
        case_id=case_id,
        actor=actor if getattr(actor, "pk", None) else None,
        at=timezone.now(),
    )
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="fleet.registration",
        entity_id=registration.pk,
        before={"status": before},
        after={"status": to, "reason": reason},
    )
    return registration


def cancel_registration(*, actor: Any, registration: Registration, reason: str) -> Registration:
    """Cancel: status CANCELLED (history), live QR tokens revoked, vehicle CANCELLED, driver
    assignments ended. The plate serial stays used."""
    with transaction.atomic():
        reg = Registration.objects.select_for_update().get(pk=registration.pk)
        if reg.status not in LIVE_REGISTRATION_STATUSES:
            raise services._err("REGISTRATION_NOT_LIVE")
        set_status(actor=actor, registration=reg, to=RegistrationStatus.CANCELLED, reason=reason)
        reg.qr_tokens.filter(revoked_at__isnull=True).update(
            revoked_at=timezone.now(), revoke_reason=f"Registration cancelled: {reason}"[:300]
        )
        vehicle = reg.vehicle
        vehicle.status = VehicleStatus.CANCELLED
        vehicle.stamp(actor)
        vehicle.save()
        services.end_assignments(actor=actor, vehicle=vehicle, reason="Registration cancelled")
    return reg


def suspend_registration(*, actor: Any, registration: Registration, reason: str) -> Registration:
    """Suspend: status SUSPENDED (history), vehicle SUSPENDED. QR tokens stay live and driver
    assignments are kept — a suspension is reversible, unlike cancellation. Only an ACTIVE
    registration can be suspended."""
    if not reason.strip():
        raise BusinessRuleError.from_code("REASON_REQUIRED")
    with transaction.atomic():
        reg = Registration.objects.select_for_update().get(pk=registration.pk)
        if reg.status != RegistrationStatus.ACTIVE:
            raise BusinessRuleError.from_code("REGISTRATION_NOT_ACTIVE")
        set_status(actor=actor, registration=reg, to=RegistrationStatus.SUSPENDED, reason=reason)
        vehicle = reg.vehicle
        vehicle.status = VehicleStatus.SUSPENDED
        vehicle.stamp(actor)
        vehicle.save(update_fields=["status", "updated_at", "updated_by"])
        events.emit(
            "registration.suspended",
            payload={"registration_id": reg.pk},
            actor=actor,
        )
    return reg
