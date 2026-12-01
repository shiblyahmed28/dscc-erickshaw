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


def vehicle_new(model_id: Any, **over: Any) -> dict[str, Any]:
    """By default the vehicle is picked from the chassis master (R3.2), the normal path. Passing
    ``chassis_no`` or ``motor_no`` (or ``manual=True``) makes it a manual entry instead."""
    n = next(_n)
    manual = bool(over.pop("manual", False)) or "chassis_no" in over or "motor_no" in over
    if manual:
        veh = {"chassis_no": f"WCH{n:06d}", "motor_no": f"WMT{n:06d}", "model": str(model_id)}
        veh.update(over)
        return {"mode": "new", "vehicle": veh}
    model = ApprovedModel.objects.select_related("manufacturer").get(pk=model_id)
    chassis = chassis_services.create_chassis(
        actor=None,
        manufacturer_id=model.manufacturer_id,
        chassis_no=f"WCH{n:06d}",
        motor_no=f"WMT{n:06d}",
        model=model.model_name,
        seat_capacity=model.passenger_capacity,
    )
    return {"mode": "new", "chassis_master_id": str(chassis.pk), "vehicle": dict(over)}


def zone_garage(zone: Any, **over: Any) -> dict[str, Any]:
    data = {
        "op_zone_id": str(zone.pk),
        "garage": {
            "mode": "new",
            "garage": {
                "name_bn": "গ্যারেজ",
                "name_en": "Garage",
                "lon": IN_WARD[0],
                "lat": IN_WARD[1],
                "capacity": 10,
            },
        },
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
        self.model = fleet_services.create_model(
            actor=actor, manufacturer_id=self.maker.pk, model_name="S4", passenger_capacity=4
        )
        # a form picks only an approved garage (X1.2)
        self.garage = make_garage(self.ward, status=GarageStatus.APPROVED)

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
