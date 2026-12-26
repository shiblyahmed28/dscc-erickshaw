from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.utils import timezone
from rest_framework.authentication import BaseAuthentication
from rest_framework.test import APIClient

from apps.core import settings_store
from apps.geo.models import SRID, OpZone, Ward
from apps.ride.enums import TariffStatus
from apps.ride.models import ServiceArea, Tariff

ACCOUNT = "6f0d2a0e-53f0-4a51-9d0f-0a5b2c6f3d11"
SADARGHAT = (90.4125, 23.7085)
GULISTAN = (90.4120, 23.7265)
UTTARA = (90.3990, 23.8740)


class FakeRideAuth(BaseAuthentication):
    """Stands in for the ride token of RD1.2: ``Ride <anything>`` is one account."""

    def authenticate(self, request):
        if not request.headers.get("Authorization", "").startswith("Ride "):
            return None
        return SimpleNamespace(is_authenticated=True, pk=ACCOUNT, ride_account_id=ACCOUNT), None

    def authenticate_header(self, request):
        return "Ride"


def box(west, south, east, north):
    ring = ((west, south), (east, south), (east, north), (west, north), (west, south))
    return MultiPolygon(Polygon(ring), srid=SRID)


def point(pair):
    return Point(pair[0], pair[1], srid=SRID)


@pytest.fixture
def zone(db):
    zone = OpZone.objects.create(
        code="Z1",
        area_code_bn="ক",
        area_code_en="KA",
        name_bn="জোন ১",
        name_en="Zone 1",
        colour_name_bn="নীল",
        colour_name_en="Blue",
        colour_hex="#1d4ed8",
    )
    Ward.objects.create(
        number=1,
        name_bn="ওয়ার্ড ১",
        name_en="Ward 1",
        op_zone=zone,
        boundary=box(90.40, 23.70, 90.42, 23.74),
    )
    return zone


@pytest.fixture
def area(zone):
    return ServiceArea.objects.create(
        code="DSCC", name_bn="ঢাকা দক্ষিণ", name_en="Dhaka South",
        boundary=box(90.36, 23.68, 90.48, 23.78),
    )  # fmt: skip


@pytest.fixture
def make_tariff(db):
    def make(**kw):
        last = Tariff.objects.order_by("-version_no").first()
        values = {
            "version_no": (last.version_no if last else 0) + 1,
            "status": TariffStatus.APPROVED,
            "approved_at": timezone.now(),
            "effective_from": timezone.now() - timedelta(days=1),
            "base_fare": Decimal("30.00"),
            "base_km": Decimal("1.00"),
            "per_km": Decimal("12.50"),
            "min_fare": Decimal("30.00"),
            "night_start": "22:00",
            "night_end": "06:00",
            "night_multiplier": Decimal("1.25"),
            "prebook_fee": Decimal("10.00"),
            "rounding": 5,
        }
        tariff = Tariff.objects.create(**{**values, **kw})
        tariff.refresh_from_db()
        return tariff

    return make


@pytest.fixture
def setting(db):
    def put(code, value):
        settings_store.save_current(code, value, group="ride")

    return put


@pytest.fixture
def ride_on(setting):
    setting("RIDE_ENABLED", True)


@pytest.fixture
def staff(django_user_model, grant):
    n = {"i": 0}

    def make(*codes, **scope):
        n["i"] += 1
        user = django_user_model.objects.create_user(
            f"ride{n['i']}@dscc.local", "pw-12345-test", user_type="STAFF"
        )
        if codes:
            grant(user, *codes, **scope)
        client = APIClient()
        client.force_authenticate(user)
        client.user = user  # type: ignore[attr-defined]
        return client

    return make


@pytest.fixture
def app(settings):
    """A client signed in to the app, by the fake class."""
    settings.RIDE_AUTHENTICATION_CLASS = "apps.ride.tests.conftest.FakeRideAuth"
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION="Ride test")
    return client
