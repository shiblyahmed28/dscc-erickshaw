"""W8 and W9 check: a garage write must stay inside the writer's zone (hard rule 3)."""

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.core.models import AuditLog
from apps.fleet.tests.factories import make_ward, make_zone
from apps.geo.models import Garage
from apps.iam import access
from apps.iam.enums import ScopeType
from apps.iam.models import Role, UserRole
from apps.iam.testing import user_kwargs_for_role

pytestmark = pytest.mark.django_db
URL = "/api/v1/geo/garages/"


@pytest.fixture
def two_zones(db):
    call_command("seed_permissions", verbosity=0)
    call_command("seed_roles", verbosity=0)
    mine = make_zone("Z1", "ক", "KA")
    other = make_zone("Z2", "খ", "KHA")
    make_ward(1, mine, 90.40, 23.70)
    make_ward(2, other, 90.42, 23.70)
    return mine, other


@pytest.fixture
def officer(django_user_model, two_zones):
    user = django_user_model.objects.create_user(
        "zone@dscc.local",
        "pw-12345-test",
        user_type="STAFF",
        **user_kwargs_for_role("officer"),
    )
    UserRole.objects.create(
        user=user,
        role=Role.objects.get(code="officer"),
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[two_zones[0].pk],
    )
    access.bump_user_version(user.pk)
    c = APIClient()
    c.force_authenticate(user)
    return c


def body(lon):
    return {"name_bn": "গ্যারেজ", "name_en": "Garage", "lon": lon, "lat": 23.705}


def test_a_garage_cannot_be_created_by_hand(officer):
    """X7.3: a garage is created only by a licence (REVISION_X §2 item 6), so the endpoint
    refuses a hand-made row — the zone rule is not even reached."""
    made = officer.post(URL, body(90.405), format="json")
    assert made.status_code == 403, made.content
    assert not Garage.objects.exists()
    assert not AuditLog.objects.filter(entity="geo.garage").exists()


def test_a_garage_cannot_be_moved_into_another_zone(officer, two_zones):
    """Hard rule 3 still holds for a garage: a writer may not move one into another zone. The
    garage is made the way the licence module makes it (the endpoint no longer creates one)."""
    from apps.geo import place_services

    garage = place_services.create_place(
        actor=None,
        kind="garage",
        lon=90.405,
        lat=23.705,
        name_bn="গ্যারেজ",
        name_en="Garage",
        # the garage comes from a licence (ADR-X59 point 1); the endpoint no longer creates one
        by_licence=True,
    )
    before = Garage.objects.get(pk=garage.pk).location

    moved = officer.patch(f"{URL}{garage.pk}/", {"lon": 90.425, "lat": 23.705}, format="json")

    assert moved.status_code == 403, moved.content
    assert Garage.objects.get(pk=garage.pk).location == before
