"""The yearly renewal of a garage or charging point licence (X7.2; REVISION_X §8.4 item 5).

The renewal itself is generic (the workflow's ``LICENCE_RENEWAL`` application, the fee
``GAR_RENEW`` / ``CHG_RENEW`` and ``licensing.services.renew``); what the module adds is that
the **geo place follows the licence**: the garage's (or the charging point's) own last day is the
licence's last day, and a garage that also holds a charging point carries the charging licence's
last day in its two charging columns.

The hook runs inside the renewal's transaction, so a failure there fails the renewal.
"""

import logging
from typing import Any

from apps.core import audit
from apps.core.enums import AuditAction

logger = logging.getLogger(__name__)

ENTITY = {
    "garage": "geo.garage",
    "charging_point": "geo.charging_point",
}


def _place_of(licence: Any) -> Any:
    """The geo place the licence belongs to (the garage or the charging point)."""
    from apps.geo.models import ChargingPoint, Garage

    subject = licence.subject
    if isinstance(subject, (Garage, ChargingPoint)):
        return subject
    return None


def _write_place_valid_to(*, place: Any, licence: Any, actor: Any) -> None:
    """The place carries the licence's last day."""
    before = {"licence_valid_to": str(place.licence_valid_to)}
    place.licence_valid_to = licence.valid_until
    place.stamp(actor if getattr(actor, "pk", None) else None)
    place.save(update_fields=["licence_valid_to", "updated_at", "updated_by"])
    audit.record(
        actor=actor if getattr(actor, "pk", None) else None,
        action=AuditAction.UPDATE,
        entity=ENTITY["garage"] if hasattr(place, "garage_no") else ENTITY["charging_point"],
        entity_id=place.pk,
        before=before,
        after={"licence_valid_to": str(place.licence_valid_to)},
    )


def _write_charging_valid_to(*, licence: Any, actor: Any) -> None:
    """A garage that also holds a charging point carries the charging licence's last day in its
    two charging columns (the link between the two places is these columns, not a foreign key)."""
    from apps.geo.models import Garage

    garage = Garage.objects.filter(charging_licence_no=licence.licence_no).first()
    if garage is None:
        return
    before = {"charging_licence_valid_to": str(garage.charging_licence_valid_to)}
    garage.charging_licence_valid_to = licence.valid_until
    garage.stamp(actor if getattr(actor, "pk", None) else None)
    garage.save(update_fields=["charging_licence_valid_to", "updated_at", "updated_by"])
    audit.record(
        actor=actor if getattr(actor, "pk", None) else None,
        action=AuditAction.UPDATE,
        entity=ENTITY["garage"],
        entity_id=garage.pk,
        before=before,
        after={"charging_licence_valid_to": str(garage.charging_licence_valid_to)},
    )


def on_licence_renewed(licence: Any, actor: Any) -> None:
    """The licence was renewed: its place carries the new last day, and so does a garage that
    holds the charging point. Inside the renewal's transaction."""
    place = _place_of(licence)
    if place is not None:
        _write_place_valid_to(place=place, licence=licence, actor=actor)
    _write_charging_valid_to(licence=licence, actor=actor)
