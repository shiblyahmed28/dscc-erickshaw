"""Stage 3: registered e-rickshaws, each one a counter application walked through the real chain
(fees, fitness inspection and countersign, approvals, issue, handover)."""

from typing import Any

from django.db import transaction

from apps.core.demo_data import kit, makers
from apps.fleet.models import ChassisMaster
from apps.geo import licensing_view
from apps.geo.models import Garage
from apps.workflow import services, simulation
from apps.workflow.models import Application

# ``stop_at`` of an application left unpaid (``run_to_end`` pays every fee it meets, so it can only
# stop at an officer's stage)
UNPAID = "UNPAID"


def licensed_garages() -> list[Garage]:
    approved = (
        Garage.objects.filter(status="APPROVED", is_active=True, ward__op_zone__isnull=False)
        .select_related("ward__op_zone")
        .order_by("created_at")
    )
    ids = licensing_view.licensed_place_ids(approved)
    return [g for g in approved if g.pk in ids]


def _documents(actor: Any, number: int) -> dict[str, Any]:
    faces = iter((number * 2, number * 2 + 1))  # two different invented faces per owner (X17)

    def item(key: str, pdf: bool) -> dict[str, str]:
        if key == "photo":
            made = kit.face(actor, "APPLICATION_DOC", next(faces))
        else:
            made = kit.placeholder(actor, "APPLICATION_DOC", key, pdf=pdf)
        return {"key": key, "file_id": str(made.pk)}

    return {
        "receipt_no": f"DEMO-R-{number}",
        "items": [
            item("nid_copy", True),
            item("photo", False),
            item("photo", False),
            item("signature", False),
            item("signed_form", True),
        ],
    }


def application(
    actor: Any, index: int, chassis: ChassisMaster, garage: Garage, stop_at: str | None = None
) -> Any:
    """A NEW registration application of the demo person ``index``; ``stop_at`` leaves it waiting
    at that officer's stage (or ``UNPAID``)."""
    owner = kit.person(actor, index, as_owner=True)
    who = kit.identity(index)
    app = services.start_draft(
        actor=actor, type="NEW", basic={"name_en": who.name_en, "mobile": who.mobile}
    )
    app = simulation.buy_form(app, actor)
    zone = garage.ward.op_zone
    steps: dict[str, Any] = {
        "owner": {"mode": "existing", "person_id": str(owner.pk)},
        "vehicle": {"mode": "new", "chassis_master_id": str(chassis.pk), "vehicle": {}},
        "zone_garage": {
            "op_zone_id": str(zone.pk),
            "garage": {"mode": "existing", "garage_id": str(garage.pk)},
            "owner_is_garage_owner": garage.owner_person_id == owner.pk,
        },
        "drivers": {"drivers": []},
        "documents": _documents(actor, index),
        "declaration": {"signed": True},
    }
    for step, data in steps.items():
        app, _ = services.save_step(actor=actor, application=app, step=step, data=data)
    app = services.submit_application(actor=actor, application=app)
    if stop_at == UNPAID:
        return app  # submitted: the applicant's first fee is due
    return simulation.run_to_end(
        app, payer=actor, officer=actor, stop_at=(stop_at,) if stop_at else ()
    )


def has_application(index: int) -> bool:
    person = kit.find_person(index)
    return (
        person is not None
        and Application.objects.filter(type="NEW", applicant_person=person).exists()
    )


def stock(actor: Any, counts: kit.Counts) -> int:
    garages = licensed_garages()
    if not garages:
        raise RuntimeError("no licensed garage: the garage stage must run first")
    made = 0
    for i in range(counts.vehicles):
        index = kit.OWNERS + i
        if has_application(index):
            continue
        chassis = ChassisMaster.objects.get(chassis_no=makers.used_chassis_no(i))
        with transaction.atomic():
            app = application(actor, index, chassis, garages[i % len(garages)])
            if app.state != "COLLECTED":
                raise RuntimeError(f"{app.application_no} stopped at {app.state}")
        made += 1
    return made


def registrations(counts: kit.Counts) -> list[Any]:
    """The registrations of the demo owners, in owner order."""
    from apps.fleet.models import Registration

    ids: list[Any] = []
    for i in range(counts.vehicles):
        person = kit.find_person(kit.OWNERS + i)
        app = Application.objects.filter(type="NEW", applicant_person=person).first()
        if app is not None and app.registration_id:
            ids.append(app.registration_id)
    found = {
        str(r.pk): r for r in Registration.objects.filter(pk__in=ids).select_related("vehicle")
    }
    return [found[str(pk)] for pk in ids if str(pk) in found]
