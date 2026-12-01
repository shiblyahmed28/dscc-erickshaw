"""X2.6: the demo cities DSCC, DNCC and CCC with their API keys (``HUB_CITY_KEYS``) and a few
counts that the other cities "reported" for demo NIDs of the mock portal. Safe to repeat.

The demo counts are hashed here the way another city's server would hash them (with
``NATIONAL_NID_PEPPER``); the hub itself only stores and serves the hashes."""

import hashlib
import hmac

from django.conf import settings
from django.core.management.base import BaseCommand

from hub.models import City, Count

CITIES = {
    "DSCC": ("ঢাকা দক্ষিণ সিটি কর্পোরেশন", "Dhaka South City Corporation"),
    "DNCC": ("ঢাকা উত্তর সিটি কর্পোরেশন", "Dhaka North City Corporation"),
    "CCC": ("চট্টগ্রাম সিটি কর্পোরেশন", "Chattogram City Corporation"),
}
# (demo NID of the mock portal, city, kind, count): what the other cities hold
DEMO_COUNTS = (
    ("9990000000001", "DNCC", "ERICKSHAW", 2),
    ("9990000000001", "CCC", "ERICKSHAW", 1),
    ("9990000000002", "DNCC", "ERICKSHAW", 5),
    ("9990000000003", "CCC", "DRIVING", 1),
    ("9990000000004", "DNCC", "GARAGE", 1),
    ("9990000000005", "DNCC", "ERICKSHAW", 4),
)


def keys_from_settings() -> dict[str, str]:
    out: dict[str, str] = {}
    for item in settings.HUB_CITY_KEYS.split(","):
        code, _, key = item.strip().partition(":")
        if code and key:
            out[code.strip()] = key.strip()
    return out


def national_hash(nid: str) -> str:
    return hmac.new(
        settings.NATIONAL_NID_PEPPER.encode("utf-8"), nid.encode("ascii"), hashlib.sha256
    ).hexdigest()


class Command(BaseCommand):
    help = "Create the demo cities of the mock national hub and a few demo counts. Safe to repeat."

    def handle(self, *args, **options) -> None:
        keys = keys_from_settings()
        for code, (bn, en) in CITIES.items():
            city, _ = City.objects.update_or_create(
                code=code, defaults={"name_bn": bn, "name_en": en}
            )
            if code in keys:
                city.set_key(keys[code])
                city.save(update_fields=["api_key_hash"])
        if not settings.NATIONAL_NID_PEPPER:
            self.stdout.write("seed_hub: 3 cities; no NATIONAL_NID_PEPPER, so no demo counts")
            return
        for nid, code, kind, count in DEMO_COUNTS:
            Count.objects.update_or_create(
                city=City.objects.get(code=code),
                nid_hash=national_hash(nid),
                kind=kind,
                defaults={"count": count},
            )
        self.stdout.write(f"seed_hub: 3 cities, {len(DEMO_COUNTS)} demo counts")
