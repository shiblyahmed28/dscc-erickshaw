"""X3.5: the module landing counts: permission by permission, scoped, staff only."""

from typing import Any

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.core.modules import MODULE_CODES
from apps.iam.enums import ScopeType
from apps.iam.models import Role, UserRole, organisation_of_kind
from apps.reports import modules

pytestmark = pytest.mark.django_db
BASE = "/api/v1/reports/modules/"


def client(user: Any) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def staff(django_user_model):
    def make(name: str):
        return django_user_model.objects.create_user(f"{name}@dscc.local", "pw", user_type="STAFF")

    return make


def test_every_count_belongs_to_a_module_and_runs(admin_user):
    """Every query works for a super administrator (a renamed field fails here)."""
    call_command("seed_permissions", verbosity=0)
    assert {c.module for c in modules.COUNTS} == set(MODULE_CODES)
    assert len({(c.module, c.key) for c in modules.COUNTS}) == len(modules.COUNTS)
    for code in MODULE_CODES:
        rows = modules.summary(admin_user, code)
        assert len(rows) == len([c for c in modules.COUNTS if c.module == code]), code
        assert all(r["value"] >= 0 and r["path"].startswith("/") for r in rows)


def test_a_count_needs_its_permission(staff, grant):
    nobody = staff("nobody")
    assert client(nobody).get(BASE + "administration/").json() == {
        "module": "administration",
        "counts": [],
    }
    reader = staff("reader")
    grant(reader, "page.roles")
    counts = client(reader).get(BASE + "administration/").json()["counts"]
    assert [c["key"] for c in counts] == ["roles"]


def test_a_count_is_scoped_like_its_list(rbac_world, staff, grant):
    from apps.fleet.tests.factories import make_garage, make_ward, make_zone
    from apps.geo.enums import GarageStatus

    zone, other = make_zone("Z61"), make_zone("Z62", "ঘ", "GH")
    make_garage(make_ward(61, other), status=GarageStatus.APPROVED)
    zonal = staff("zonal")
    grant(zonal, "page.garages", scope_type=ScopeType.OP_ZONE, scope_ids=[zone.pk])
    assert modules.summary(zonal, "garage") == [{"key": "garages", "path": "/garages", "value": 0}]
    city = staff("city")
    grant(city, "page.garages")
    assert modules.summary(city, "garage")[0]["value"] == 1


def test_a_committee_seat_counts_nothing_city_wide(rbac_world, django_user_model):
    user = django_user_model.objects.create_user(
        "member@committee.local",
        "pw",
        user_type="STAFF",
        organisation=organisation_of_kind("COMMITTEE"),
    )
    UserRole.objects.create(user=user, role=Role.objects.get(code="committee_member"))
    for code in MODULE_CODES:
        assert all(row["value"] == 0 for row in modules.summary(user, code)), code


@pytest.fixture
def rbac_world(db):
    for command in ("seed_permissions", "seed_roles"):
        call_command(command, verbosity=0)


def test_citizens_and_unknown_modules_are_refused(django_user_model, staff):
    citizen = django_user_model.objects.create_user("c@example.com", None, user_type="CITIZEN")
    assert client(citizen).get(BASE + "registration/").status_code == 403
    assert client(staff("s")).get(BASE + "nothing/").status_code == 404
