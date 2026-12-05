"""Dev only (W5.1): file one synthetic counter application and walk it through every stage of the
NEW_REGISTRATION chain, printing each status, so the tracker can be watched
(``make simulate-application``). Needs PAYMENT_MODE=mock and a DSCC administrator (``make
seed-dev-users``). Its data lives in its own zone ``SIMZ`` far from Dhaka; NIDs start with 999.

X7.3: a garage is created **only by a licence** (REVISION_X §2 item 6), so the command cannot
make one by hand any more. It files a **garage licence application** and walks it to the issue,
and the garage that comes out of it is the one the vehicle is linked to.
"""

import secrets
import time
from datetime import date, timedelta
from typing import Any

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.core import pii
from apps.fleet import chassis_services
from apps.fleet import services as fleet_services
from apps.fleet.models import ApprovedModel, Manufacturer
from apps.geo.models import OpZone
from apps.iam.models import User
from apps.person.models import Person
from apps.workflow import services, simulation
from apps.workflow.models import Application


def _nid() -> str:
    while True:
        nid = "999" + str(secrets.randbelow(10**7)).zfill(7)
        if (
            not nid.endswith("0000")
            and not Person.objects.filter(nid_hash=pii.nid_hash(nid)).exists()
        ):
            return nid


def _admin() -> User:
    user = (
        User.objects.filter(
            is_active=True,
            user_type="STAFF",
            role_assignments__role__code__in=["dscc_admin", "super_admin"],
        )
        .order_by("email")
        .first()
    )
    if user is None:
        raise CommandError("no `dscc_admin` user: run `make seed-dev-users` first")
    return user


def _world(actor: Any) -> tuple[OpZone, ApprovedModel]:
    """An existing ward of a zone (the vehicle is registered in it) and the simulation maker."""
    from apps.geo.models import Ward

    ward = (
        Ward.objects.filter(is_active=True, op_zone__isnull=False, boundary__isnull=False)
        .select_related("op_zone")
        .order_by("number")
        .first()
    )
    if ward is None or ward.op_zone is None or ward.boundary is None:
        raise CommandError("no ward with a zone and a boundary: run `make seed` first")
    maker = Manufacturer.objects.filter(code="SIM").first() or fleet_services.create_manufacturer(
        actor=actor,
        code="SIM",
        name_bn="সিমুলেশন মোটরস",
        name_en="Simulation Motors",
        licence_no="L-SIM",
        licence_valid_to=date.today() + timedelta(days=3650),
    )
    model = ApprovedModel.objects.filter(manufacturer=maker, model_name="SIM-4P").first()
    if model is None:
        model = fleet_services.create_model(
            actor=actor, manufacturer_id=maker.pk, model_name="SIM-4P", passenger_capacity=4
        )
    return ward.op_zone, model


def _garage_by_licence() -> Any:
    """A garage that holds a **live licence**, so a vehicle may be linked to it.

    X7.3: a garage is created only by a licence (REVISION_X §2 item 6), so the command cannot
    make one by hand any more. It takes an approved garage that already holds its licence —
    the demo garages of the seed do (the data migration ``geo.0010`` gave them one)."""
    from apps.geo.models import Garage

    garage = (
        Garage.objects.filter(status="APPROVED", is_active=True)
        .exclude(owner_person__isnull=True)
        .order_by("created_at")
        .first()
    )
    if garage is None:
        raise CommandError(
            "no approved garage with a licence: run `make seed` first (the demo garages carry "
            "their licences)"
        )
    return garage


class Command(BaseCommand):
    help = "File one synthetic application and walk it through every stage (dev only)."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--pause", type=float, default=0.0, help="seconds to wait per step")

    def handle(self, *args: Any, **options: Any) -> None:
        if settings.PAYMENT_MODE != "mock":
            raise CommandError("PAYMENT_MODE must be mock: this command pays through the mock")
        from apps.workflow.tests import factories as f

        call_command("seed_fees", verbosity=0)
        call_command("seed_policies", verbosity=0)
        actor = _admin()
        with transaction.atomic():
            zone, model = _world(actor)
            stamp = f"{int(time.time()) % 10**8:08d}"
            chassis = chassis_services.create_chassis(
                actor=actor,
                manufacturer_id=model.manufacturer_id,
                chassis_no=f"SIMCH{stamp}",
                motor_no=f"SIMMT{stamp}",
                model=model.model_name,
                seat_capacity=model.passenger_capacity,
            )
            place = _garage_by_licence()
            garage = f.zone_garage(zone, garage=place)
            app = services.start_draft(
                actor=actor,
                type="NEW",
                basic={"name_en": "SIMULATED OWNER", "mobile": "01712" + stamp[-6:]},
            )
            app = simulation.buy_form(app, actor)
            steps = {
                "owner": f.owner_new(nid=_nid(), mobile="01712" + stamp[-6:]),
                "vehicle": {"mode": "new", "chassis_master_id": str(chassis.pk), "vehicle": {}},
                "zone_garage": garage,
                "drivers": {"drivers": [{"shift": "DAY", "who": "owner"}]},
                "documents": f.documents_full(),
                "declaration": {"signed": True},
            }
            for step, data in steps.items():
                app, _ = services.save_step(actor=actor, application=app, step=step, data=data)
            app = services.submit_application(actor=actor, application=app)
        self.stdout.write(f"{app.application_no}: {app.state}")
        self.stdout.write(f"officer tracker: /api/v1/workflow/applications/{app.pk}/tracker/")
        pause = float(options["pause"])

        def show(a: Application) -> None:
            self.stdout.write(f"  -> {a.state}")
            if pause:
                time.sleep(pause)

        done = simulation.run_to_end(app, payer=actor, officer=actor, on_step=show)
        self.stdout.write(self.style.SUCCESS(f"{done.application_no}: {done.state}"))
