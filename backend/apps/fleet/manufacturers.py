"""Manufacturer licence and seat capacities (W4.1).

A manufacturer has a licence number and an expiry date. Chassis can be added and submitted only
while the licence is valid and the manufacturer is ACTIVE; a daily job suspends the ones that
expired and tells them. The admin sets which seat counts (2, 4) a manufacturer may build; its
models and chassis must use one of them.
"""

from collections.abc import Iterable
from datetime import date, timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, events
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError

from .enums import ManufacturerStatus, ModelStatus
from .models import ApprovedModel, ChassisMaster, Manufacturer, ManufacturerCapacity

SEATS = (2, 4)


def licence_valid(maker: Manufacturer, on: date | None = None) -> bool:
    on = on or timezone.localdate()
    return bool(
        maker.is_active
        and maker.status == ManufacturerStatus.ACTIVE
        and maker.licence_no.strip()
        and maker.licence_valid_to is not None
        and maker.licence_valid_to >= on
    )


def assert_licence_valid(maker: Manufacturer) -> None:
    if not licence_valid(maker):
        raise BusinessRuleError.from_code("MANUFACTURER_LICENCE_INVALID")


def allowed_seats(maker: Manufacturer) -> list[int]:
    return sorted(maker.capacities.values_list("seats", flat=True))


def clean_seats(seats: Iterable[Any]) -> list[int]:
    try:
        wanted = sorted({int(s) for s in seats})
    except TypeError, ValueError:
        raise BusinessRuleError.from_code("CAPACITY_INVALID") from None
    if not wanted or any(s not in SEATS for s in wanted):
        raise BusinessRuleError.from_code("CAPACITY_INVALID")
    return wanted


@transaction.atomic
def set_capacities(
    *, actor: Any, manufacturer: Manufacturer, seats: Iterable[Any], request: Any = None
) -> list[int]:
    """Make ``seats`` the allowed seat counts. One that models or chassis already use cannot be
    taken away (history stays valid)."""
    wanted = clean_seats(seats)
    locked = Manufacturer.objects.select_for_update().get(pk=manufacturer.pk)
    before = allowed_seats(locked)
    for gone in set(before) - set(wanted):
        in_use = (
            ApprovedModel.objects.filter(
                manufacturer=locked, passenger_capacity=gone, status=ModelStatus.APPROVED
            ).exists()
            or ChassisMaster.objects.filter(manufacturer=locked, seat_capacity=gone).exists()
        )
        if in_use:
            raise BusinessRuleError.from_code("CAPACITY_IN_USE", seats=gone)
    for seat in set(wanted) - set(before):
        row = ManufacturerCapacity(manufacturer=locked, seats=seat)
        row.stamp(actor)
        row.save()
    ManufacturerCapacity.objects.filter(
        manufacturer=locked, seats__in=set(before) - set(wanted)
    ).delete()
    if before != wanted:
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="fleet.manufacturer_capacity",
            entity_id=locked.pk,
            before={"seats": before},
            after={"seats": wanted},
            request=request,
        )
    return wanted


def expire_licences(today: date | None = None) -> int:
    """Suspend every ACTIVE manufacturer whose licence ended before ``today`` and notify them.
    Idempotent: a suspended manufacturer is not touched again."""
    today = today or timezone.localdate()
    expired = list(
        Manufacturer.objects.filter(
            status=ManufacturerStatus.ACTIVE, licence_valid_to__lt=today, is_active=True
        )
    )
    for maker in expired:
        with transaction.atomic():
            locked = Manufacturer.objects.select_for_update().get(pk=maker.pk)
            if locked.status != ManufacturerStatus.ACTIVE:
                continue
            locked.status = ManufacturerStatus.SUSPENDED
            locked.save(update_fields=["status", "updated_at"])
            audit.record(
                actor=None,
                action=AuditAction.CONFIG_CHANGE,
                entity="fleet.manufacturer",
                entity_id=locked.pk,
                before={"status": ManufacturerStatus.ACTIVE},
                after={"status": locked.status, "reason": "licence expired"},
            )
            events.emit(
                "manufacturer.licence_expired",
                payload={"manufacturer": str(locked.pk)},
                actor=None,
            )
    return len(expired)


LICENCE_WARNING_DAYS = (30, 7)  # days before the end of the licence on which the maker is told


def warn_expiring(today: date | None = None) -> int:
    """Tell an ACTIVE manufacturer 30 and 7 days before its licence ends. Runs hourly with the
    expiry job, so a notice is sent at most once per manufacturer per day count."""
    from apps.core.models import EventLog

    today = today or timezone.localdate()
    sent = 0
    for days in LICENCE_WARNING_DAYS:
        due = today + timedelta(days=days)
        for maker in Manufacturer.objects.filter(
            status=ManufacturerStatus.ACTIVE, is_active=True, licence_valid_to=due
        ):
            already = EventLog.objects.filter(
                code="manufacturer.licence_expiring",
                payload__manufacturer=str(maker.pk),
                payload__days_left=days,
                payload__valid_to=str(due),
            ).exists()
            if already:
                continue
            events.emit(
                "manufacturer.licence_expiring",
                payload={
                    "manufacturer": str(maker.pk),
                    "days_left": days,
                    "valid_to": str(due),
                },
                actor=None,
            )
            sent += 1
    return sent
