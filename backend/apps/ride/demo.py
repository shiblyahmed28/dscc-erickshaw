"""Demonstration data (compose profile ``demo``): the tariff of the specification's example, the
well-known places of Dhaka South with approximate public coordinates, and one service area over all
zones. It never touches what is there already, and does not switch the module on."""

from datetime import time, timedelta
from decimal import Decimal
from typing import Any

from django.contrib.gis.db.models import Union
from django.contrib.gis.geos import MultiPolygon, Point
from django.db import transaction
from django.utils import timezone

from apps.core import city
from apps.geo.models import SRID, OpZone

from .enums import TariffStatus
from .models import Place, ServiceArea, Tariff
from .selectors import zone_of

# Bangla name, English name, latitude, longitude
LANDMARKS: tuple[tuple[str, str, float, float], ...] = (
    ("সদরঘাট", "Sadarghat", 23.7085, 90.4125),
    ("আহসান মঞ্জিল", "Ahsan Manzil", 23.7086, 90.4060),
    ("লালবাগ কেল্লা", "Lalbagh Fort", 23.7189, 90.3881),
    ("গুলিস্তান", "Gulistan", 23.7265, 90.4120),
    ("মতিঝিল শাপলা চত্বর", "Motijheel Shapla Square", 23.7265, 90.4217),
    ("ঢাকা মেডিকেল কলেজ হাসপাতাল", "Dhaka Medical College Hospital", 23.7256, 90.3976),
    ("বাংলাদেশ সচিবালয়", "Bangladesh Secretariat", 23.7294, 90.4086),
    ("আজিমপুর", "Azimpur", 23.7282, 90.3847),
    ("যাত্রাবাড়ী মোড়", "Jatrabari Crossing", 23.7104, 90.4348),
    ("সায়েদাবাদ বাস টার্মিনাল", "Sayedabad Bus Terminal", 23.7155, 90.4263),
    ("কমলাপুর রেলস্টেশন", "Kamalapur Railway Station", 23.7320, 90.4262),
    ("শাহবাগ মোড়", "Shahbagh Crossing", 23.7381, 90.3957),
    ("টিএসসি", "TSC", 23.7327, 90.3963),
    ("কার্জন হল", "Curzon Hall", 23.7274, 90.4019),
    ("কেন্দ্রীয় শহীদ মিনার", "Central Shaheed Minar", 23.7273, 90.3966),
    ("বায়তুল মোকাররম", "Baitul Mukarram", 23.7293, 90.4130),
    ("পল্টন মোড়", "Paltan Crossing", 23.7330, 90.4125),
    ("কাকরাইল মোড়", "Kakrail Crossing", 23.7375, 90.4093),
    ("শান্তিনগর মোড়", "Shantinagar Crossing", 23.7391, 90.4135),
    ("মালিবাগ মোড়", "Malibagh Crossing", 23.7438, 90.4130),
    ("খিলগাঁও রেলগেট", "Khilgaon Rail Gate", 23.7444, 90.4265),
    ("বাসাবো", "Basabo", 23.7417, 90.4308),
    ("মুগদা মেডিকেল কলেজ হাসপাতাল", "Mugda Medical College Hospital", 23.7315, 90.4303),
    ("নিউ মার্কেট", "New Market", 23.7333, 90.3836),
    ("নীলক্ষেত মোড়", "Nilkhet Crossing", 23.7323, 90.3867),
    ("সায়েন্স ল্যাব মোড়", "Science Lab Crossing", 23.7389, 90.3835),
    ("ধানমন্ডি ৩২", "Dhanmondi 32", 23.7515, 90.3778),
    ("হাজারীবাগ", "Hazaribagh", 23.7340, 90.3680),
    ("চকবাজার", "Chawkbazar", 23.7163, 90.3960),
    ("বংশাল", "Bangshal", 23.7172, 90.4062),
    ("সূত্রাপুর", "Sutrapur", 23.7085, 90.4190),
    ("ওয়ারী", "Wari", 23.7180, 90.4175),
    ("মিটফোর্ড হাসপাতাল", "Mitford Hospital", 23.7110, 90.4000),
    ("গেন্ডারিয়া", "Gendaria", 23.7037, 90.4243),
)


ROAD = 0.0005  # degrees, about 50 m


@transaction.atomic
def seed(actor: Any = None) -> dict[str, int]:
    """What was made: {"tariff": 0 or 1, "area": 0 or 1, "places": n}."""
    made = {"tariff": 0, "area": 0, "places": 0}
    if not Tariff.objects.exists():
        now = timezone.now()
        Tariff.objects.create(
            version_no=1,
            status=TariffStatus.APPROVED,
            effective_from=now - timedelta(days=1),
            base_fare=Decimal("30"),
            base_km=Decimal("1"),
            per_km=Decimal("12.50"),
            per_wait_min=Decimal("1"),
            free_wait_min=3,
            min_fare=Decimal("30"),
            prebook_fee=Decimal("10"),
            night_start=time(22, 0),
            night_end=time(6, 0),
            night_multiplier=Decimal("1.25"),
            rounding=5,
            note="Demonstration tariff",
            approved_at=now,
            approved_by=actor,
            created_by=actor,
            updated_by=actor,
        )
        made["tariff"] = 1
    here = city.get_city()
    if not ServiceArea.objects.filter(code=here.code).exists():
        shape = OpZone.objects.filter(is_active=True, boundary__isnull=False).aggregate(
            all=Union("boundary")
        )["all"]
        if shape is not None:
            # out and in again: the outlines leave out the wide roads between two zones, and a
            # landmark on such a road (Gulistan) must not be "outside the service area"
            shape = shape.buffer(ROAD).buffer(-ROAD)
            if shape.geom_type == "Polygon":
                shape = MultiPolygon(shape, srid=SRID)
            ServiceArea.objects.create(
                code=here.code,
                name_bn=here.name_bn,
                name_en=here.name_en,
                boundary=shape,
                created_by=actor,
                updated_by=actor,
            )
            made["area"] = 1
    for sort, (bn, en, lat, lon) in enumerate(LANDMARKS, start=1):
        if Place.objects.filter(name_en=en).exists() or Place.objects.filter(name_bn=bn).exists():
            continue
        point = Point(lon, lat, srid=SRID)
        Place.objects.create(
            name_bn=bn,
            name_en=en,
            location=point,
            zone=zone_of(point),
            sort=sort * 10,
            created_by=actor,
            updated_by=actor,
        )
        made["places"] += 1
    return made
