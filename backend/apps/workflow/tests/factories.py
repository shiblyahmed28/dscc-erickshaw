"""Inputs for the wizard steps, valid by default so a test changes only what it is about."""

import itertools
from datetime import date, timedelta
from typing import Any

from apps.core.models import File
from apps.fleet import chassis_services
from apps.fleet import services as fleet_services
from apps.fleet.models import ApprovedModel
from apps.fleet.tests.factories import make_garage, make_ward, make_zone
from apps.geo.enums import GarageStatus
from apps.person.tests.factories import fake_nid
from apps.workflow import services, simulation
from apps.workflow.models import Application

_n = itertools.count(1)
IN_WARD = (90.405, 23.705)  # inside the ward made by make_ward(.., 90.40, 23.70)


BASIC = {"name_bn": "রহিম উদ্দিন", "name_en": "RAHIM UDDIN", "mobile": "01712344521"}


def app_file(purpose: str = "APPLICATION_DOC", mime: str = "application/pdf") -> File:
    n = File.objects.count() + 1
    return File.objects.create(
        bucket="b",
        object_key=f"w/{n}-{next(_n)}.pdf",
        original_name="x.pdf" if mime == "application/pdf" else "x.png",
        mime_type=mime,
        size_bytes=1,
        sha256="0" * 64,
        purpose=purpose,
    )


def person_input(**over: Any) -> dict[str, Any]:
    base = {
        "name_bn": "রহিম উদ্দিন",
        "name_en": "RAHIM UDDIN",
        "date_of_birth": "1988-03-12",
        "gender": "MALE",
        "mobile": "01712344521",
        "nid": fake_nid(),
    }
    base.update(over)
    return base


def owner_new(**over: Any) -> dict[str, Any]:
    return {"mode": "new", "person": person_input(**over)}


def vehicle_new(model_id: Any, claim_user: Any = None, **over: Any) -> dict[str, Any]:
    """The vehicle is picked from the chassis master (R3.2; X2.2: the only way). A chassis is made
    for it. ``claim_user`` is the citizen whose sale-code check the pick carries (an online
    application needs it)."""
    n = next(_n)
    model = ApprovedModel.objects.select_related("manufacturer").get(pk=model_id)
    chassis = chassis_services.create_chassis(
        actor=None,
        manufacturer_id=model.manufacturer_id,
        chassis_no=over.pop("chassis_no", f"WCH{n:06d}"),  # the numbers of the chassis made
        motor_no=over.pop("motor_no", f"WMT{n:06d}"),
        model=model.model_name,
        seat_capacity=model.passenger_capacity,
    )
    block: dict[str, Any] = {"mode": "new", "chassis_master_id": str(chassis.pk)}
    if claim_user is not None:
        block["claim_token"] = chassis_services.claim_token(user_id=claim_user.pk, chassis=chassis)
    return {**block, "vehicle": dict(over)}


def zone_garage(zone: Any, garage: Any = None, **over: Any) -> dict[str, Any]:
    """The zone and an APPROVED garage with room (X2.2: a garage is only picked, never typed in).
    Without ``garage`` the first approved garage of the zone is used, or one is made."""
    from apps.geo.models import Garage, Ward

    if isinstance(garage, dict):  # a garage block as the form sends it
        return {"op_zone_id": str(zone.pk), "garage": garage, **over}
    if garage is None:
        garage = Garage.objects.filter(
            ward__op_zone=zone, status=GarageStatus.APPROVED, is_active=True
        ).first()
    if garage is None:
        ward = Ward.objects.filter(op_zone=zone).first() or make_ward(next(_n) + 100, zone)
        garage = make_garage(ward, status=GarageStatus.APPROVED)
    data = {
        "op_zone_id": str(zone.pk),
        "garage": {"mode": "existing", "garage_id": str(garage.pk)},
        "owner_is_garage_owner": True,
    }
    data.update(over)
    return data


def drivers_two() -> dict[str, Any]:
    return {
        "drivers": [
            {
                "shift": "DAY",
                "who": "new",
                "person": person_input(name_en="DRIVER ONE", date_of_birth="1990-01-01"),
            },
            {
                "shift": "NIGHT",
                "who": "new",
                "person": person_input(name_en="DRIVER TWO", date_of_birth="1991-01-01"),
            },
        ]
    }


def documents_full() -> dict[str, Any]:
    items = [
        {"key": "nid_copy", "file_id": str(app_file().pk)},
        {"key": "photo", "file_id": str(app_file(mime="image/png").pk)},
        {"key": "photo", "file_id": str(app_file(mime="image/png").pk)},
        {"key": "signature", "file_id": str(app_file(mime="image/png").pk)},
        {"key": "signed_form", "file_id": str(app_file().pk)},
    ]
    return {"receipt_no": "R-1001", "items": items}


def documents_for_app(app: Any) -> dict[str, Any]:
    """The full set of ``documents_full`` plus what only this application type needs (X1.4: a
    REGULARISE application shows that the vehicle on the road is the applicant's)."""
    data = documents_full()
    if app.type == "REGULARISE":
        data["items"].append({"key": "vehicle_proof", "file_id": str(app_file().pk)})
    return data


class World:
    """A zone with one ward, an approved model and a manufacturer."""

    def __init__(self, actor: Any) -> None:
        from apps.iam.testing import give_counter_rights

        give_counter_rights(actor)  # X2.3: the counter operator who files receipts
        self.actor = actor
        self.zone = make_zone("Z9", "গ", "GA")
        self.ward = make_ward(1, self.zone)
        self.maker = fleet_services.create_manufacturer(
            actor=actor,
            name_bn="নমুনা",
            name_en="Sample Motors",
            licence_no="L-SAMPLE",
            licence_valid_to=date.today() + timedelta(days=365),
        )
        # X3.1 (ADR-X31): the licence record has a first day; the sample maker has been licensed
        # for a while, so tests that travel back a few days still find it valid
        from apps.licensing.models import Licence

        Licence.objects.filter(organisation_id=self.maker.organisation_id).update(
            valid_from=date.today() - timedelta(days=90)
        )
        self.model = fleet_services.create_model(
            actor=actor, manufacturer_id=self.maker.pk, model_name="S4", passenger_capacity=4
        )
        # a form picks only an approved garage (X1.2)
        # X7.3: a garage is created only by a licence, and a garage licence needs a person as
        # its holder — so the world's garage has an owner (a garage owner of its own, the
        # vehicle's owner is somebody else).
        from apps.person.tests.factories import make_person

        self.garage = make_garage(
            self.ward,
            make_person(actor, name_bn="গ্যারেজ মালিক", name_en="GARAGE OWNER"),
            status=GarageStatus.APPROVED,
        )

    def draft(self, type: str = "NEW") -> Application:
        """A counter form that is bought (number issued, FORM_BOUGHT), ready for Form-1."""
        return simulation.buy_form(self.unbought(type), self.actor)

    def unbought(self, type: str = "NEW") -> Application:
        """A draft whose form fee is not paid yet (no number)."""
        return services.start_draft(actor=self.actor, type=type, basic=BASIC)

    def fill(self, app: Application, **over: Any) -> Application:
        """Save all six steps with valid data; ``over`` replaces the data of named steps."""
        data = {
            "owner": owner_new(),
            "vehicle": vehicle_new(self.model.pk),
            "zone_garage": zone_garage(self.zone),
            "drivers": drivers_two(),
            "documents": documents_for_app(app),
            "declaration": {"signed": True},
        }
        data.update(over)
        for step, payload in data.items():
            app, _ = services.save_step(actor=self.actor, application=app, step=step, data=payload)
        return app


def approve_garage(app: Any) -> Any:
    """What DSCC does before the final approval (X1.2): the garage typed on the form is
    approved. Returns the application."""
    from apps.geo.models import Garage

    if app.vehicle_id:
        Garage.objects.filter(
            vehicle_links__vehicle_id=app.vehicle_id, vehicle_links__period__upper_inf=True
        ).update(status=GarageStatus.APPROVED)
    return app


__all__ = ["World", "approve_garage", "date"]
