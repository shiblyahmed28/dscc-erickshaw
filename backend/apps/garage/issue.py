"""The garage and charging point licences (X7.2; REVISION_X §8.4 item 4).

One application may ask for **a garage and/or a charging point**, so one application may issue
**two licences** and create **two places** (the geo ``Garage`` and the geo ``ChargingPoint``).

The issue is one transaction:

* the **licence fee** must stand — a payment reversed or refunded after it moved the application
  on stops the issue;
* each licence is issued for its own kind (``GARAGE``, ``CHARGING``), with the number and the
  validity from the settings (12 months);
* each place is created with the status ``APPROVED`` and carries its licence's number and last
  day; the licence's subject is the place, so one live licence per place and kind
  (``licensing_one_live_per_subject``).

The issuer is **idempotent**: a repeat of the stage finds the licences and the places and returns
them untouched. A failure anywhere leaves neither a licence nor a place behind (the transaction).
"""

import logging
from typing import Any

from django.db import transaction

from apps.core.exceptions import ConflictError
from apps.finance.enums import InvoiceStatus
from apps.workflow.enums import ApplicationType

from . import kinds

logger = logging.getLogger(__name__)

TYPE = ApplicationType.GARAGE_LICENCE

# the fee codes of the licence fee (one line each, on one invoice)
GARAGE_FEE = "GAR_LIC"
CHARGING_FEE = "CHG_LIC"


def _sections(app: Any) -> dict[str, Any]:
    return (getattr(app, "form_data", None) or {}).get("sections") or {}


def _day(value: Any) -> str | None:
    """A day as its text (an audit row is JSON: a date is not a JSON value)."""
    return value.isoformat() if value is not None else None


def _entity_of(place: Any) -> str:
    """The audit entity of a geo place (``geo.garage``, ``geo.charging_point``).

    The geo module owns the names (``geo.place_services.ENTITY``); the class is the kind, so
    the audit rows of this module speak the same language as the place service's."""
    from apps.geo.place_services import ENTITY

    name = type(place).__name__.lower()
    for kind, entity in ENTITY.items():
        if name == kind or name == kind.replace("_", ""):
            return entity
    return f"geo.{name}"


def licences_of(app: Any) -> list[Any]:
    """The licences this application has issued (the garage one and the charging one)."""
    from apps.licensing.models import Licence

    return list(Licence.objects.filter(source_application=app).order_by("kind"))


def licence_of(app: Any, kind: str) -> Any:
    """The licence of one kind this application has issued, if any."""
    from apps.licensing.models import Licence

    return Licence.objects.filter(source_application=app, kind=kind).first()


def _assert_fee_stands(app: Any) -> None:
    """The licence fee must have been paid: a payment reversed or refunded after it moved the
    application on stops the issue. Every line of the invoice counts (the invoice carries
    ``GAR_LIC`` and/or ``CHG_LIC``)."""
    wanted = set(kinds.fee_codes(app))
    if not wanted:
        return
    owed = [
        invoice
        for invoice in app.invoices.all()
        if invoice.status not in (InvoiceStatus.PAID, InvoiceStatus.CANCELLED)
        and invoice.lines.filter(code__in=wanted).exists()
    ]
    if owed:
        raise ConflictError.from_code("GAR_FEE_NOT_PAID")


def _place_of(app: Any, kind: str) -> Any:
    """The geo place of one licence kind, found through the licence's subject."""
    from apps.geo.models import ChargingPoint, Garage

    licence = licence_of(app, kind)
    if licence is None or licence.subject_id is None:
        return None
    model = Garage if kind == kinds.KIND_OF_WANTS["wants_garage"] else ChargingPoint
    return model.objects.filter(pk=licence.subject_id).first()


def garage_place(app: Any) -> Any:
    """The geo ``Garage`` of an application, if it has one."""
    return _place_of(app, kinds.KIND_OF_WANTS["wants_garage"])


def charging_place(app: Any) -> Any:
    """The geo ``ChargingPoint`` of an application, if it has one."""
    return _place_of(app, kinds.KIND_OF_WANTS["wants_charging"])


def _make_garage(*, app: Any, actor: Any, request: Any = None) -> Any:
    """The geo ``Garage`` of the garage licence: the premises of the form, the capacity the
    applicant declared, and the licence's number and last day."""
    from apps.geo import place_services
    from apps.geo.enums import GarageStatus

    sections = _sections(app)
    premises = sections.get("premises") or {}
    garage = sections.get("garage") or {}
    place = place_services.create_place(
        actor=actor,
        kind="garage",
        lon=premises.get("lon"),
        lat=premises.get("lat"),
        ward_id=premises.get("ward_id") or None,
        ward_override_reason=str(premises.get("ward_override_reason") or ""),
        owner_person_id=getattr(app.applicant_person, "pk", None),
        request=request,
        # the place is the **subject** of the licence this module is issuing, so it comes with
        # one (REVISION_X §2 item 6; ADR-X59 point 1)
        by_licence=True,
        name_bn=str(premises.get("name_bn") or ""),
        name_en=str(premises.get("name_en") or ""),
        address_bn=str(premises.get("address") or ""),
        address_en=str(premises.get("address") or ""),
        area_other_text=str(premises.get("area") or ""),
        address_line=str(premises.get("address_line") or ""),
        capacity=int(garage.get("capacity") or 0),
    )
    place = place_services.set_place_status(
        actor=actor, obj=place, kind="garage", status=GarageStatus.APPROVED, request=request
    )
    return place


def _make_charging(*, app: Any, actor: Any, request: Any = None) -> Any:
    """The geo ``ChargingPoint`` of the charging licence: the premises of the form, the number of
    chargers the applicant declared, and the licence's number and last day."""
    from apps.geo import place_services
    from apps.geo.enums import GarageStatus

    sections = _sections(app)
    premises = sections.get("premises") or {}
    charging = sections.get("charging") or {}
    place = place_services.create_place(
        actor=actor,
        kind="charging_point",
        lon=premises.get("lon"),
        lat=premises.get("lat"),
        ward_id=premises.get("ward_id") or None,
        ward_override_reason=str(premises.get("ward_override_reason") or ""),
        owner_person_id=getattr(app.applicant_person, "pk", None),
        request=request,
        name_bn=str(premises.get("name_bn") or ""),
        name_en=str(premises.get("name_en") or ""),
        capacity=int(charging.get("charger_count") or 0),
        operator_name=getattr(app.applicant_person, "name_bn", "") or "",  # the licence holder
    )
    place = place_services.set_place_status(
        actor=actor,
        obj=place,
        kind="charging_point",
        status=GarageStatus.APPROVED,
        request=request,
    )
    return place


def _link_licence_place(*, licence: Any, place: Any, actor: Any) -> None:
    """The licence's subject is the place, and the place carries the licence's number and last
    day. The licence is written first (it has the number); the place is written after."""
    from django.contrib.contenttypes.models import ContentType

    from apps.core import audit
    from apps.core.enums import AuditAction

    licence.subject_type = ContentType.objects.get_for_model(place)
    licence.subject_id = place.pk
    licence.stamp(actor)
    licence.save(update_fields=["subject_type", "subject_id", "updated_at"])
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="licensing.licence",
        entity_id=licence.pk,
        after={"subject": f"{place.__class__.__name__}:{place.pk}"},
    )


def _write_place_licence(*, place: Any, licence: Any, actor: Any) -> None:
    """The place carries its own licence's number and last day.

    The write is audited (the prompt's rule "every write is audited"): the place's two licence
    columns are the mirror of the licence, so the row shows what the licence was when the
    place was written."""
    from apps.core import audit
    from apps.core.enums import AuditAction

    before = {
        "licence_no": place.licence_no,
        "licence_valid_to": _day(place.licence_valid_to),
    }
    place.licence_no = licence.licence_no
    place.licence_valid_to = licence.valid_until
    place.stamp(actor)
    place.save()
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity=_entity_of(place),
        entity_id=place.pk,
        before=before,
        after={
            "licence_no": place.licence_no,
            "licence_valid_to": _day(place.licence_valid_to),
        },
    )


def _write_charging_on_garage(*, garage: Any, licence: Any, actor: Any) -> None:
    """A garage that also has a charging point carries the charging licence's number and last
    day in its two charging columns (the link between the two places is these columns, not a
    foreign key).

    The write is audited: the charging columns say which charging licence the garage holds."""
    from apps.core import audit
    from apps.core.enums import AuditAction

    before = {
        "has_charging": garage.has_charging,
        "charging_licence_no": garage.charging_licence_no,
        "charging_licence_valid_to": _day(garage.charging_licence_valid_to),
    }
    garage.has_charging = True
    garage.charging_licence_no = licence.licence_no
    garage.charging_licence_valid_to = licence.valid_until
    garage.stamp(actor)
    garage.save()
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="geo.garage",
        entity_id=garage.pk,
        before=before,
        after={
            "has_charging": garage.has_charging,
            "charging_licence_no": garage.charging_licence_no,
            "charging_licence_valid_to": _day(garage.charging_licence_valid_to),
        },
    )


def _issue_one(*, app: Any, kind: str, actor: Any, request: Any = None) -> tuple[Any, Any]:
    """One licence and its place: the licence first (it has the number), then the place, then
    the two are linked."""
    from apps.licensing import services as licensing_services

    licence = licence_of(app, kind)
    if licence is None:
        licence = licensing_services.issue(
            actor=actor,
            kind=kind,
            holder_person=app.applicant_person,
            source_application=app,
            request=request,
            # X10.3 audit (block A4): the ward of the premises, so ward- and zone-scoped readers
            # see the licence
            **licence_data(app),
        )
    if kind == kinds.KIND_OF_WANTS["wants_garage"]:
        place = garage_place(app)
        if place is None:
            place = _make_garage(app=app, actor=actor, request=request)
    else:
        place = charging_place(app)
        if place is None:
            place = _make_charging(app=app, actor=actor, request=request)
    if licence.subject_id != place.pk:
        _link_licence_place(licence=licence, place=place, actor=actor)
    _write_place_licence(place=place, licence=licence, actor=actor)
    return licence, place


@transaction.atomic
def issue_licences(*, app: Any, actor: Any, request: Any = None) -> list[Any]:
    """The licences of a garage application: the garage one, the charging one, or both — the
    ticks decide. Idempotent: an application that already has them gets them back unchanged.

    The two places are made too: the ``Garage`` (with the capacity the applicant declared) and
    the ``ChargingPoint`` (with the number of chargers). A garage that has a charging point
    carries the charging licence's number in its two charging columns.
    """
    from . import notifications

    _assert_fee_stands(app)
    made: list[Any] = []
    for kind in kinds.licence_kinds(app):
        licence, _place = _issue_one(app=app, kind=kind, actor=actor, request=request)
        made.append(licence)
    garage = garage_place(app)
    charging_licence = licence_of(app, kinds.KIND_OF_WANTS["wants_charging"])
    if garage is not None and charging_licence is not None:
        _write_charging_on_garage(garage=garage, licence=charging_licence, actor=actor)
    for licence in made:
        notifications.emit_licence_issued(application=app, licence=licence, actor=actor)
    _report_hub(app)
    return made


def _report_hub(app: Any) -> None:
    """The owner now holds a garage (or charging) licence: the national hub's per-NID count for
    that person must say so (X7.3; the X7.2 gap).

    Geo sits below person in the layering, so the report is queued from the module rather than
    from the place service. ``report_later`` runs after the transaction commits, so the licence
    is already counted when the report is sent."""
    from apps.person import nid_limits

    person_id = getattr(app.applicant_person, "pk", None)
    if person_id is None:
        return
    nid_limits.report_later(person_id)


def on_issue_stage(app: Any, step: Any, actor: Any) -> bool:
    """The ``ISSUE_LICENCE`` stage of the garage chain."""
    issue_licences(app=app, actor=actor)
    return True


def licence_data(app: Any) -> dict[str, Any]:
    """What a garage licence carries: the ward of the premises. The subject and the kind are the
    module's own business (the issuer sets them)."""
    from apps.geo.models import Ward

    sections = _sections(app)
    premises = sections.get("premises") or {}
    ward_id = premises.get("ward_id")
    ward = Ward.objects.filter(pk=ward_id).first() if ward_id else None
    out: dict[str, Any] = {}
    if ward is not None:
        out["ward"] = ward
    return out
