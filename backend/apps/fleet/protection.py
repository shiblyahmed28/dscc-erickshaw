"""X5.4: the freeze that protects a chassis (REVISION_X §8.2).

A chassis is frozen after ``CHASSIS_FAILED_ATTEMPTS_FREEZE`` wrong citizen checks inside
``CHASSIS_FAILED_WINDOW_HOURS``, or when a registration shows a duplicate chassis or motor number.
While frozen it cannot be sold, claimed, picked, reserved or registered. An officer unfreezes it
with a reason. Citizens never learn any of this."""

from datetime import timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, events, settings_store
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError

from . import chassis_policy
from .enums import FreezeReason, VehicleStatus
from .models import ChassisClaimAttempt, ChassisMaster, Vehicle

_NOBODY = "00000000-0000-0000-0000-000000000000"
ENTITY = "fleet.chassis"


def _actor(user: Any) -> Any:
    return user if getattr(user, "pk", None) else None


def freeze(
    *, chassis_id: Any, reason: str, actor: Any = None, request: Any = None, alert: bool = True
) -> bool:
    """Freeze one chassis and alert DSCC and Police; False when it already is frozen. ``alert``
    False is for a caller that raises its own, more specific alert (the chip check, X13.2)."""
    with transaction.atomic():
        locked = ChassisMaster.objects.select_for_update().filter(pk=chassis_id).first()
        if locked is None or locked.frozen_at is not None:
            return False
        locked.frozen_at = timezone.now()
        locked.freeze_reason = FreezeReason(reason).value
        locked.save(update_fields=["frozen_at", "freeze_reason", "updated_at"])
        audit.record(
            actor=_actor(actor),
            action=AuditAction.UPDATE,
            entity=ENTITY,
            entity_id=locked.pk,
            before={"frozen": False},
            after={"frozen": True, "reason": locked.freeze_reason},
            request=request,
        )
        if alert:
            events.emit(
                "chassis.suspicious_attempt",
                payload={"chassis": str(locked.pk), "reason": locked.freeze_reason},
                actor=_actor(actor),
            )
    return True


def unfreeze(
    *, actor: Any, chassis: ChassisMaster, reason: str, request: Any = None
) -> ChassisMaster:
    """An officer lifts the freeze. Attempts made before this are not counted again."""
    reason = (reason or "").strip()[:500]
    if not reason:
        raise BusinessRuleError.from_code("CHASSIS_UNFREEZE_REASON_REQUIRED")
    with transaction.atomic():
        locked = ChassisMaster.objects.select_for_update().get(pk=chassis.pk)
        if locked.frozen_at is None:
            raise BusinessRuleError.from_code("CHASSIS_NOT_FROZEN")
        before = {"frozen": True, "reason": locked.freeze_reason}
        locked.frozen_at = None
        locked.freeze_reason = ""
        locked.unfrozen_at = timezone.now()
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity=ENTITY,
            entity_id=locked.pk,
            before=before,
            after={"frozen": False, "unfreeze_reason": reason},
            request=request,
        )
    return locked


def record_failed_check(*, chassis: ChassisMaster | None, user: Any, counted: bool) -> None:
    """A refused citizen check. The same queries run whether the chassis exists, is a draft or is
    already frozen; only the one check that freezes it writes more. ``counted`` ones (a wrong code
    on a free, approved chassis) count towards the freeze."""
    with transaction.atomic():
        pk: Any = chassis.pk if chassis is not None else _NOBODY
        locked = ChassisMaster.objects.select_for_update().filter(pk=pk).first()
        ChassisClaimAttempt.objects.create(
            chassis=locked, user=_actor(user), counted=counted and locked is not None
        )
        since = timezone.now() - timedelta(
            hours=int(settings_store.get_value("CHASSIS_FAILED_WINDOW_HOURS"))
        )
        if locked is not None and locked.unfrozen_at is not None:
            since = max(since, locked.unfrozen_at)
        failures = ChassisClaimAttempt.objects.filter(chassis_id=pk, counted=True, at__gt=since)
        limit = int(settings_store.get_value("CHASSIS_FAILED_ATTEMPTS_FREEZE"))
        reached = failures.count() >= limit
        if (
            reached
            and counted
            and locked is not None
            and locked.frozen_at is None
            and chassis_policy.active().freezes_failed_attempts  # X16: a switch stops new freezes
        ):
            freeze(chassis_id=locked.pk, reason=FreezeReason.FAILED_ATTEMPTS)


def freeze_for_duplicate(
    *, chassis: ChassisMaster, duplicate_vehicle_ids: list[Any], actor: Any = None
) -> bool:
    """A registration found another vehicle with this chassis or motor number. The unfinished
    vehicle an earlier application left for this very record is not such a duplicate."""
    others = Vehicle.objects.filter(pk__in=duplicate_vehicle_ids).exclude(
        status=VehicleStatus.DRAFT, chassis_master_id=chassis.pk
    )
    if not others.exists():
        return False
    if not chassis_policy.active().freeze_on_duplicate:
        # X16: the duplicate stays flagged on the application and never creates a second vehicle;
        # only the new freeze is not made (a freeze that exists stays until an officer lifts it).
        # The officers are told all the same: they decide what to do
        if chassis.frozen_at is None:
            events.emit(
                "chassis.duplicate_found",
                payload={"chassis": str(chassis.pk), "reason": FreezeReason.DUPLICATE_SERIAL.value},
                actor=_actor(actor),
            )
        return False
    return freeze(chassis_id=chassis.pk, reason=FreezeReason.DUPLICATE_SERIAL, actor=actor)
