"""Manufacturer licence and seat capacities (W4.1).

A manufacturer has a licence number and an expiry date. Chassis can be added and submitted only
while the licence is valid and the manufacturer is ACTIVE; an hourly job suspends the ones that
expired. The admin sets which seat counts (2, 4) a manufacturer may build; its models and chassis
must use one of them.

X3.1 (ADR-X31): the licence itself is the MANUFACTURER record of the shared licensing engine
(``licensing.Licence``); the number and date on the manufacturer row are its mirror, kept in step
by ``licensing.services.sync_manufacturer_licence``. A licence is valid only when both say so, so a
suspended or cancelled licence stops chassis work. The holder is told of the end through the
licence events (``licence.expiring``, ``licence.expired``), no longer through manufacturer ones.
"""

from collections.abc import Iterable
from datetime import date
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError

from .enums import ManufacturerStatus, ModelStatus
from .models import ApprovedModel, ChassisMaster, Manufacturer, ManufacturerCapacity

SEATS = (2, 4)


def licence_valid(maker: Manufacturer, on: date | None = None) -> bool:
    """The maker is active and its MANUFACTURER licence record is valid (X3.1), and the mirrored
    number and date on the maker row agree."""
    from apps.licensing import selectors as licensing

    on = on or timezone.localdate()
    return bool(
        maker.is_active
        and maker.status == ManufacturerStatus.ACTIVE
        and maker.licence_no.strip()
        and maker.licence_valid_to is not None
        and maker.licence_valid_to >= on
        and licensing.manufacturer_licence_valid(maker.organisation_id, on)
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
    """Suspend every ACTIVE manufacturer whose licence ended before ``today``. Idempotent: a
    suspended manufacturer is not touched again. The holder is told by the licence job
    (``licence.expired``, X3.1), not here."""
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
            locked.suspended_for_expiry = True
            locked.save(update_fields=["status", "suspended_for_expiry", "updated_at"])
            audit.record(
                actor=None,
                action=AuditAction.CONFIG_CHANGE,
                entity="fleet.manufacturer",
                entity_id=locked.pk,
                before={"status": ManufacturerStatus.ACTIVE},
                after={"status": locked.status, "reason": "licence expired"},
            )
    return len(expired)


def on_licence_renewed(licence: Any, actor: Any) -> None:
    """X5.3: the company's licence was renewed (the renewal application). The manufacturer row
    mirrors the new last day, and a company that was suspended only because its licence ran out
    works again; one an administrator suspended stays suspended. Inside the renewal's
    transaction."""
    from apps.licensing.enums import LicenceStatus

    maker = (
        Manufacturer.objects.select_for_update()
        .filter(organisation_id=licence.organisation_id, licence_no=licence.licence_no)
        .first()
    )
    if maker is None:
        return
    before = {"licence_valid_to": str(maker.licence_valid_to), "status": maker.status}
    maker.licence_valid_to = licence.valid_until
    if maker.suspended_for_expiry and licence.status == LicenceStatus.ACTIVE:
        maker.status = ManufacturerStatus.ACTIVE
        maker.suspended_for_expiry = False
    maker.stamp(actor if getattr(actor, "pk", None) else None)
    maker.save(
        update_fields=[
            "licence_valid_to",
            "status",
            "suspended_for_expiry",
            "updated_at",
            "updated_by",
        ]
    )
    audit.record(
        actor=actor if getattr(actor, "pk", None) else None,
        action=AuditAction.CONFIG_CHANGE,
        entity="fleet.manufacturer",
        entity_id=maker.pk,
        before=before,
        after={"licence_valid_to": str(maker.licence_valid_to), "status": maker.status},
    )
