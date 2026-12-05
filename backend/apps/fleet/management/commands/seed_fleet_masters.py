"""Sample manufacturers, approved models, garages, charging points and parking areas.

Everything is marked ``is_sample`` and uses invented names ("Sample Motors"): DSCC must replace it
with the real BUET-approved models and the real registries. Idempotent. Needs the sample wards
(``seed_geo``).
"""

import re
from datetime import timedelta
from typing import Any

from django.apps import apps as django_apps
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.fleet.enums import ManufacturerStatus, ModelStatus
from apps.fleet.models import ApprovedModel, Manufacturer
from apps.geo import licensing_adoption, place_services
from apps.geo.enums import GarageStatus
from apps.geo.models import ChargingPoint, Garage, ParkingArea, Ward

MAKERS = [
    ("নমুনা মোটরস", "Sample Motors", [("SM-2P", 2), ("SM-4P", 4)]),
    ("নমুনা ইলেকট্রিক", "Sample Electric", [("SE-4P", 4)]),
]
# (ward number, bn name, en name)
PLACES: dict[str, list[tuple[int, str, str]]] = {
    "garage": [
        (3, "নমুনা গ্যারেজ ১", "Sample Garage 1"),
        (30, "নমুনা গ্যারেজ ২", "Sample Garage 2"),
        (55, "নমুনা গ্যারেজ ৩", "Sample Garage 3"),
    ],
    "charging_point": [
        (10, "নমুনা চার্জিং পয়েন্ট ১", "Sample Charging Point 1"),
        (45, "নমুনা চার্জিং পয়েন্ট ২", "Sample Charging Point 2"),
    ],
    "parking_area": [
        (20, "নমুনা পার্কিং ১", "Sample Parking 1"),
        (60, "নমুনা পার্কিং ২", "Sample Parking 2"),
    ],
}
MODELS: dict[str, Any] = {
    "garage": Garage,
    "charging_point": ChargingPoint,
    "parking_area": ParkingArea,
}


class Command(BaseCommand):
    help = "Seed SAMPLE manufacturers, models and map places (safe to run repeatedly)."

    @staticmethod
    def _licence(maker: Manufacturer) -> None:
        """W4.1: a sample manufacturer gets a licence valid for a year, its organisation (the dev
        manufacturer administrator belongs to MFR-SAMPLE) and both seat counts. Re-running renews
        an expired sample licence so the portal can be tried again."""
        from django.utils import timezone

        from apps.fleet import manufacturers
        from apps.iam.models import Organisation
        from apps.iam.services import organisations
        from apps.licensing import services as licensing

        today = timezone.localdate()
        if not maker.licence_no or (maker.licence_valid_to or today) < today:
            # the whole name, so two sample makers never share a number (X3.1: it is unique)
            slug = re.sub(r"[^A-Z0-9]+", "-", maker.name_en.upper()).strip("-")[:40]
            maker.licence_no = maker.licence_no or f"SAMPLE-LIC-{slug}"
            maker.licence_valid_to = today + timedelta(days=365)
            maker.status = ManufacturerStatus.ACTIVE
        if maker.organisation_id is None:
            org = Organisation.objects.filter(code="MFR-SAMPLE").first()
            if org is None or Manufacturer.objects.filter(organisation=org).exists():
                org = organisations.create_manufacturer_organisation(
                    actor=None, code=maker.name_en, name_bn=maker.name_bn, name_en=maker.name_en
                )
            maker.organisation = org
        maker.save()
        # X3.1 (ADR-X31): the licence itself is a record of the licensing engine
        licensing.sync_manufacturer_licence(actor=None, manufacturer=maker)
        if not maker.capacities.exists():
            manufacturers.set_capacities(actor=None, manufacturer=maker, seats=(2, 4))

    def handle(self, *args: Any, **options: Any) -> None:
        makers = models = places = 0
        with transaction.atomic():
            for name_bn, name_en, rows in MAKERS:
                maker, made = Manufacturer.objects.get_or_create(
                    name_en=name_en, defaults={"name_bn": name_bn, "is_sample": True}
                )
                makers += int(made)
                self._licence(maker)
                for model_name, capacity in rows:
                    _, created = ApprovedModel.objects.get_or_create(
                        manufacturer=maker,
                        model_name=model_name,
                        defaults={
                            "passenger_capacity": capacity,
                            "status": ModelStatus.APPROVED,
                            "is_sample": True,
                        },
                    )
                    models += int(created)
            for kind, place_rows in PLACES.items():
                model = MODELS[kind]
                for ward_number, name_bn, name_en in place_rows:
                    if model.objects.filter(name_en=name_en).exists():
                        continue
                    ward = Ward.objects.filter(number=ward_number, boundary__isnull=False).first()
                    if ward is None or ward.boundary is None:
                        continue  # no sample geography yet: run seed_geo first
                    point = ward.boundary.point_on_surface
                    place_services.create_place(
                        actor=None,
                        kind=kind,
                        lon=point.x,
                        lat=point.y,
                        ward_id=ward.pk,
                        name_bn=name_bn,
                        name_en=name_en,
                        capacity=20,
                        is_sample=True,
                        # X7.3: a garage is created only by a licence; the demo places are the
                        # one exception — the adoption below gives them one
                        by_licence=True,
                    )
                    places += 1
            for garage in Garage.objects.filter(is_sample=True, status=GarageStatus.PENDING):
                place_services.set_place_status(
                    actor=None, obj=garage, kind="garage", status=GarageStatus.APPROVED
                )
            # X7.3: a garage is created only by a licence, so the demo places need one too —
            # otherwise they cannot be picked in a registration (the picker needs a live
            # licence, REVISION_X §8.6) and the demo breaks. This is the live twin of the data
            # migration ``geo.0010``: a fresh database gets its demo licences here, and an
            # existing one got them from the migration.
            adopted = licensing_adoption.adopt_places(django_apps)
        self.stdout.write(
            f"seed_fleet_masters: {makers} manufacturers, {models} models, {places} places created"
            f", {adopted} demo licences adopted"
        )
