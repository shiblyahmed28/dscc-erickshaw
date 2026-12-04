import pytest
from django.core.management import call_command
from django.utils import timezone


@pytest.fixture(autouse=True)
def _rules(db):
    """Rules (MIN_AGE, SLA, NID limit) and the working calendar (holidays move the SLA date)."""
    call_command("seed_rules", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)


@pytest.fixture
def actor(django_user_model):
    return django_user_model.objects.create_user(
        "counter@dscc.local", "pw-12345-test", user_type="STAFF"
    )


@pytest.fixture
def ward(db):
    """One ward with a square boundary, so a premises pin resolves to it (X7.1).

    The garage module's own tests have their own (``apps/garage/tests/conftest.py``); the
    workflow tests need one only because the garage application is the vehicle of the generic
    engine's tests and its premises section resolves the ward from the pin."""
    from apps.geo import geometry
    from apps.geo.models import OpZone, Ward

    zone = OpZone.objects.create(
        code="ZW",
        area_code_bn="ক",
        area_code_en="KA",
        name_bn="পরীক্ষা অঞ্চল",
        name_en="Test Zone",
        colour_name_bn="নীল",
        colour_name_en="Blue",
        colour_hex="#1F6FD1",
    )
    w = Ward(number=9, name_bn="ওয়ার্ড ০৯", name_en="Ward 09", op_zone=zone)
    w.boundary = geometry.to_multi(
        {
            "type": "Polygon",
            "coordinates": [
                [[90.40, 23.70], [90.42, 23.70], [90.42, 23.72], [90.40, 23.72], [90.40, 23.70]]
            ],
        },
        geometry.POLYGONS,
    )
    w.save()
    return w
