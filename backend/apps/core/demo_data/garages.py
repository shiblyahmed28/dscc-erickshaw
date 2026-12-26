"""Stage 2: garage (and charging point) licences through their application, site visit and the
officer's decision, spread over the zones."""

from itertools import zip_longest
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core.demo_data import kit
from apps.core.i18n import bn_digits
from apps.geo.models import Ward
from apps.workflow.models import Application

_NAMES = ("আল-আমিন", "বিসমিল্লাহ", "ভাই ভাই", "মা-বাবার দোয়া", "সোনার বাংলা")


def wards_by_zone() -> list[Ward]:
    """Wards with a boundary, one zone after another, so the data covers every zone."""
    zones: dict[Any, list[Ward]] = {}
    for ward in (
        Ward.objects.filter(is_active=True, op_zone__isnull=False, boundary__isnull=False)
        .select_related("op_zone")
        .order_by("op_zone__code", "number")
    ):
        zones.setdefault(ward.op_zone_id, []).append(ward)
    return [w for row in zip_longest(*zones.values()) for w in row if w is not None]


def _sections(index: int, ward: Ward, charging: bool) -> dict[str, Any]:
    if ward.boundary is None:
        raise RuntimeError(f"ward {ward.pk} has no boundary: run seed_all first")
    point = ward.boundary.point_on_surface
    name = _NAMES[index % len(_NAMES)]
    out: dict[str, Any] = {
        "request": {
            "wants_garage": True,
            "wants_charging": charging,
            "ownership": "OWN",
            "ownership_document_no": f"DA-{2000 + index}",
        },
        "premises": {
            "name_bn": f"{name} গ্যারেজ {bn_digits(index + 1)}",
            "name_en": f"Demo Garage {index + 1}",
            "lat": round(point.y, 6),
            "lon": round(point.x, 6),
            "address": f"বাড়ি {12 + index}, রোড ৩, ওয়ার্ড {ward.number}, ঢাকা",
            "area": ward.name_bn,
        },
        "garage": {"capacity": 20, "trade_licence_no": f"TL-{5500 + index}"},
        "safety": {
            "has_fire_extinguishers": True,
            "fire_extinguisher_count": 2,
            "has_emergency_exit": True,
            "battery_storage_arrangement": "গ্যারেজের পেছনে আলাদা চার্জিং বার্থে ব্যাটারি রাখা হয়",
            "battery_disposal_arrangement": "উৎপাদকের কাছে ফেরত দেওয়ার ব্যবস্থা",
        },
    }
    if charging:
        out["charging"] = {
            "charger_count": 4,
            "charger_power_kw": "22.00",
            "charger_type": "AC",
            "has_electricity_connection": True,
            "electricity_meter_no": f"MTR-{7700 + index}",
            "electricity_provider": "DPDC",
            "uses_solar": False,
            "has_net_metering": False,
            "government_approval_no": f"GOV-{9900 + index}",
        }
    return out


def has_application(index: int) -> bool:
    person = kit.find_person(index)
    return (
        person is not None
        and Application.objects.filter(type="GARAGE_LICENCE", applicant_person=person).exists()
    )


def submit_application(actor: Any, index: int, number: int, ward: Ward, charging: bool) -> Any:
    from apps.workflow import licence_apps

    applicant = kit.person(actor, index, as_owner=True)
    app = licence_apps.create(actor=actor, type="GARAGE_LICENCE", applicant=applicant)
    kit.pay_unpaid(actor, app)
    licence_apps.save_form(actor=actor, application=app, sections=_sections(number, ward, charging))
    app.refresh_from_db()
    kit.attach_required(actor, app)
    licence_apps.submit(actor=actor, application=app)
    app.refresh_from_db()
    return app


def _visit(actor: Any, app: Any) -> None:
    """Today's site visit: scheduled, the checklists filled and signed, marked done."""
    from apps.licensing import appointments, checklists

    appointment = appointments.schedule(
        actor=actor,
        application=app,
        purpose="SITE_VISIT",
        officer_ids=[actor.pk],
        day=timezone.localdate(),
        location="গ্যারেজের ঠিকানা",
    )
    for kind in checklists.kinds_for_application(app):
        kit.run_checklist(actor, app, kind, appointment)
    appointments.record_outcome(actor=actor, appointment=appointment, status="DONE")


def licensed(actor: Any, number: int, ward: Ward, charging: bool) -> bool:
    """The garage of demo owner ``number``; False when that owner has one already."""
    index = kit.OWNERS + number
    if has_application(index):
        return False
    with transaction.atomic():
        app = submit_application(actor, index, number, ward, charging)
        kit.approve(actor, app, "VERIFICATION")
        _visit(actor, app)
        kit.approve(actor, app, "SITE_VISIT")
        kit.approve(actor, app, "DECISION")
        kit.pay_unpaid(actor, app)
    return True


def stock(actor: Any, counts: kit.Counts) -> int:
    wards = wards_by_zone()
    if not wards:
        raise RuntimeError("no ward with a boundary and a zone: run the masters seed first")
    return sum(
        licensed(actor, i, wards[i % len(wards)], i < counts.charging)
        for i in range(counts.garages)
    )
