"""The licence of a place: a garage or a charging point (X7.3; REVISION_X §8.4 item 4).

A garage is created only by a licence (X7.2), so the **licence** is the truth about it: the
place's own ``licence_no`` and ``licence_valid_to`` are a **mirror** of the licence, kept in step
by the renewal hook (``garage.renewal``), and the licence's **status** is not mirrored at all.

So a place is **licensed** when its licence is ``ACTIVE`` and inside its dates. A garage whose
licence has been **suspended** or **cancelled** is not licensed even though its mirror column
still shows a future day, and a garage with **no licence at all** is not licensed either — the
mirror column is empty in that case.

Geo sits below licensing in the layering, so the licence is reached through the app registry
rather than by importing ``apps.licensing`` at module level.
"""

from datetime import date
from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

# The licence status a place shows when it has no licence at all
NO_LICENCE = "NONE"
# The statuses a licence can hold that still leave the place in existence (the number shows)
LIVE_STATUSES = ("ACTIVE", "SUSPENDED")


def _licence_model() -> Any:
    from apps.licensing.models import Licence

    return Licence


def licence_kind_of(place: Any) -> str:
    """The licence kind a place of this kind holds: a garage holds a ``GARAGE`` licence, a
    charging point a ``CHARGING`` one."""
    return licence_kind_for_model(type(place))


def licence_kind_for_model(model: Any) -> str:
    """The licence kind a place model holds: a garage holds a ``GARAGE`` licence, a charging
    point a ``CHARGING`` one."""
    from apps.geo.models import Garage

    return "GARAGE" if model is Garage else "CHARGING"


def _subject_type(place: Any) -> Any:
    return ContentType.objects.get_for_model(place)


def licences_of(place: Any) -> Any:
    """Every licence whose subject is this place, newest first."""
    return (
        _licence_model()
        .objects.filter(
            subject_type=_subject_type(place),
            subject_id=place.pk,
            kind=licence_kind_of(place),
        )
        .order_by("-issued_at", "-created_at")
    )


def live_licence(place: Any) -> Any | None:
    """The place's live licence (``ACTIVE`` or ``SUSPENDED``), else its newest one.

    A live licence that is **suspended** is still the place's licence — the garage still exists
    and its number still shows — but the place is not licensed (a suspended garage takes no new
    vehicle)."""
    rows = licences_of(place)
    live = rows.filter(status__in=LIVE_STATUSES).first()
    return live or rows.first()


def licence_status(place: Any) -> str:
    """The place's licence status, for the officers and the map: ``ACTIVE``, ``EXPIRED``,
    ``SUSPENDED``, ``CANCELLED``, ``CLOSED`` or ``NONE`` (no licence at all)."""
    licence = live_licence(place)
    if licence is None:
        return NO_LICENCE
    return str(licence.status)


def is_licensed(place: Any, *, on: date | None = None) -> bool:
    """True when the place holds an **active** licence inside its dates.

    The dates are read from the licence itself; the place's mirror column is not consulted here,
    because the licence's status is the part the mirror does not carry. The pickers and the
    write path ask the licence (this), so a suspended, cancelled, expired or missing licence
    keeps the garage out of the applications."""
    day = on or timezone.localdate()
    licence = live_licence(place)
    if licence is None:
        return False
    if licence.status != "ACTIVE":
        return False
    if licence.valid_from and licence.valid_from > day:
        return False
    return not (licence.valid_until is not None and licence.valid_until < day)


def licensed_place_ids(places: Any, *, on: date | None = None) -> set[Any]:
    """The ids of the places that hold an active licence — for the picker, in one query.

    Both kinds of place are ``geo`` models, so one content type covers the garage and the
    charging point; the kind is checked per place afterwards."""
    from apps.geo.models import ChargingPoint, Garage

    day = on or timezone.localdate()
    place_ids = [p.pk for p in places]
    if not place_ids:
        return set()
    rows = (
        _licence_model()
        .objects.filter(
            subject_type__in=[
                ContentType.objects.get_for_model(Garage),
                ContentType.objects.get_for_model(ChargingPoint),
            ],
            subject_id__in=place_ids,
            status="ACTIVE",
            valid_from__lte=day,
        )
        .filter(Q(valid_until__isnull=True) | Q(valid_until__gte=day))
    )
    return set(rows.values_list("subject_id", flat=True))


def live_licence_filter(model: Any, *, on: date | None = None) -> Q:
    """A queryset filter that keeps only the rows of ``model`` that hold an active licence.

    One query for the whole picker: the licence is matched on the place's own id and the
    content type of the model, so the filter is an ``EXISTS`` over the licences."""
    day = on or timezone.localdate()
    licence = _licence_model()
    live = licence.objects.filter(
        subject_type=ContentType.objects.get_for_model(model),
        subject_id=OuterRef("pk"),
        kind=licence_kind_for_model(model),
        status="ACTIVE",
        valid_from__lte=day,
    ).filter(Q(valid_until__isnull=True) | Q(valid_until__gte=day))
    return Q(Exists(live))
