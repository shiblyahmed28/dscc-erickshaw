"""Sample manufacturers, approved models, garages, charging points and parking areas.

Everything is marked ``is_sample`` and uses invented names ("Sample Motors"): DSCC must replace it
with the real BUET-approved models and the real registries. Idempotent. Needs the sample wards
(``seed_geo``).
"""

from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.fleet.enums import ModelStatus
from apps.fleet.models import ApprovedModel, Manufacturer
from apps.geo import place_services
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

    def handle(self, *args: Any, **options: Any) -> None:
        makers = models = places = 0
        with transaction.atomic():
            for name_bn, name_en, rows in MAKERS:
                maker, made = Manufacturer.objects.get_or_create(
                    name_en=name_en, defaults={"name_bn": name_bn, "is_sample": True}
                )
                makers += int(made)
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
                    )
                    places += 1
        self.stdout.write(
            f"seed_fleet_masters: {makers} manufacturers, {models} models, {places} places created"
        )
