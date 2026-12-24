# ruff: noqa: F811
"""W10.2: accidents to DSCC, violation history on profiles.

Tests: accident recording, DSCC notification, violation history aggregation.
"""

from datetime import date

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.core.exceptions import BusinessRuleError
from apps.core.models import EventLog
from apps.enforcement import history, selectors, services
from apps.enforcement.enums import AccidentStatus
from apps.fleet.tests.factories import make_driver, make_person, make_row_vehicle
from apps.iam import access
from apps.iam.enums import ScopeType
from apps.iam.models import Role, UserRole
from apps.iam.testing import user_kwargs_for_role
from apps.police.models import PoliceDivision
from apps.workflow.tests.test_engine import masters  # noqa: F401  (fixture for seed data)

pytestmark = pytest.mark.django_db
_n = __import__("itertools").count(1)


@pytest.fixture(autouse=True)
def seeds(db, masters):
    call_command("seed_rules", verbosity=0)
    call_command("seed_fees", verbosity=0)
    call_command("seed_police", verbosity=0)
    call_command("seed_settings", verbosity=0)


@pytest.fixture
def division(db):
    return PoliceDivision.objects.get(code="WARI")


@pytest.fixture
def officer(django_user_model, division):
    n = next(_n)
    user = django_user_model.objects.create_user(
        f"acc{n}@police.local",
        "pw-12345-test",
        user_type="STAFF",
        full_name_en=f"Accident Officer {n}",
        **user_kwargs_for_role("case_officer"),
    )
    UserRole.objects.create(
        user=user,
        role=Role.objects.get(code="case_officer"),
        scope_type=ScopeType.POLICE_DIVISION,
        scope_ids=[division.pk],
    )
    access.bump_user_version(user.pk)
    return user


@pytest.fixture
def vehicle(officer):
    v = make_row_vehicle()
    v.stamp(officer)
    v.save()
    return v


@pytest.fixture
def driver_person(officer):
    return make_driver(officer)


@pytest.fixture
def owner_person(officer):
    return make_person(officer, name_bn="মালিক", name_en="OWNER")


def test_record_accident_creates_record(officer, division, vehicle, driver_person, owner_person):
    accident = services.record_accident(
        actor=officer,
        vehicle_id=vehicle.pk,
        driver_profile_id=driver_person.driver_profile.pk,
        owner_person_id=owner_person.pk,
        police_division_id=division.pk,
        accident_date=date(2026, 11, 15),
        location_bn="গুলশান",
        location_en="Gulshan",
        description_bn="দুর্ঘটনা হয়েছে",
        description_en="An accident occurred",
    )
    assert accident.accident_no.startswith("ACC-")
    assert accident.status == AccidentStatus.REPORTED  # X4.2: the new statuses
    involved = accident.vehicles.get()  # X4.2: vehicles are rows of their own
    assert involved.vehicle_id == vehicle.pk
    assert involved.driver_profile_id == driver_person.driver_profile.pk
    assert involved.owner_person_id == owner_person.pk
    assert accident.police_division_id == division.pk


def test_record_accident_emits_event(officer, division, vehicle):
    accident = services.record_accident(
        actor=officer,
        vehicle_id=vehicle.pk,
        police_division_id=division.pk,
        accident_date=date(2026, 11, 15),
        location_bn="গুলশান",
        location_en="Gulshan",
    )
    assert EventLog.objects.filter(
        code="accident.recorded", payload__accident_no=accident.accident_no
    ).exists()


def test_record_accident_needs_permission(django_user_model, division, vehicle):
    user = django_user_model.objects.create_user(
        "no-acc@police.local", "pw-12345-test", user_type="STAFF"
    )
    access.bump_user_version(user.pk)
    with pytest.raises(BusinessRuleError):
        services.record_accident(
            actor=user,
            vehicle_id=vehicle.pk,
            police_division_id=division.pk,
            accident_date=date(2026, 11, 15),
            location_bn="গুলশান",
            location_en="Gulshan",
        )


def test_api_create_accident(officer, division, vehicle):
    client = APIClient()
    client.force_authenticate(officer)
    url = "/api/v1/enforcement/accidents/"
    data = {
        "vehicle_id": str(vehicle.pk),
        "police_division_id": str(division.pk),
        "accident_date": "2026-11-15",
        "location_bn": "গুলশান",
        "location_en": "Gulshan",
        "description_bn": "দুর্ঘটনা",
        "description_en": "Accident",
    }
    resp = client.post(url, data, format="json")
    assert resp.status_code == 201, resp.content
    data_out = resp.json()
    assert data_out["accident_no"].startswith("ACC-")
    assert data_out["status"] == "REPORTED"  # X4.2


def test_the_vehicle_history_lists_its_accidents(officer, division, vehicle):
    made = [
        services.record_accident(
            actor=officer,
            vehicle_id=vehicle.pk,
            police_division_id=division.pk,
            accident_date=day,
            location_bn="গুলশান",
            location_en="Gulshan",
        ).accident_no
        for day in (date(2026, 11, 15), date(2026, 11, 20))
    ]
    rows = history.of_vehicle(officer, vehicle.pk)["accidents"]
    assert sorted(r["accident_no"] for r in rows) == sorted(made)


def test_the_person_history_lists_the_accidents_naming_them(
    officer, division, vehicle, owner_person
):
    accident = services.record_accident(
        actor=officer,
        vehicle_id=vehicle.pk,
        owner_person_id=owner_person.pk,
        police_division_id=division.pk,
        accident_date=date(2026, 11, 15),
        location_bn="গুলশান",
        location_en="Gulshan",
    )
    rows = history.of_person(officer, owner_person)["accidents"]
    assert [r["accident_no"] for r in rows] == [accident.accident_no]


def test_counts_do_not_credit_driverless_rows_to_a_person_who_is_not_a_driver(
    officer, division, vehicle, owner_person
):
    """FX1-1: an owner-only person raised ``RelatedObjectDoesNotExist``; and filtering on
    ``driver_profile=None`` would count every accident that has no driver."""
    services.record_accident(
        actor=officer,
        vehicle_id=vehicle.pk,
        police_division_id=division.pk,
        accident_date=date(2026, 11, 15),
        location_bn="গুলশান",
        location_en="Gulshan",
    )
    assert not hasattr(owner_person, "driver_profile")
    assert selectors.person_accident_count(owner_person) == 0
    assert selectors.person_violation_count(owner_person) == 0
    assert selectors.vehicle_accident_count(vehicle) == 1


def test_a_later_step_without_a_note_keeps_the_note_written_before(officer, division, vehicle):
    accident = services.record_accident(
        actor=officer,
        vehicle_id=vehicle.pk,
        police_division_id=division.pk,
        accident_date=date(2026, 11, 15),
        location_bn="গুলশান",
        location_en="Gulshan",
    )
    services.move_accident(
        actor=officer, accident=accident, to=AccidentStatus.UNDER_INVESTIGATION, note="সাক্ষী আছে"
    )
    accident.refresh_from_db()
    closed = services.move_accident(actor=officer, accident=accident, to=AccidentStatus.CLOSED)
    assert closed.resolution_note == "সাক্ষী আছে"
