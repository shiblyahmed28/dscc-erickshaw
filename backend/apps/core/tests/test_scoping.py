import uuid

import pytest
from rest_framework.test import APIClient

from apps.core.testing.models import ScopedThing
from apps.iam.enums import ScopeType
from apps.iam.models import User
from apps.iam.scoping import scope_queryset

pytestmark = pytest.mark.django_db
Z1, Z2, Z3 = (uuid.uuid4() for _ in range(3))
W1, W2 = uuid.uuid4(), uuid.uuid4()
O1, O2 = uuid.uuid4(), uuid.uuid4()


@pytest.fixture(autouse=True)
def urls(settings):
    settings.ROOT_URLCONF = "apps.core.testing.urls"


@pytest.fixture
def things():
    rows = {
        "a": ScopedThing.objects.create(name="a", op_zone_id=Z1, ward_id=W1, office_id=O1),
        "b": ScopedThing.objects.create(name="b", op_zone_id=Z2, ward_id=W2, office_id=O1),
        "c": ScopedThing.objects.create(name="c", op_zone_id=Z3, ward_id=W2, office_id=O2),
        "d": ScopedThing.objects.create(name="d", op_zone_id=None, ward_id=None, office_id=None),
    }
    return rows


@pytest.fixture
def staff():
    return User.objects.create_user("s@dscc.local", "pw-12345-test", user_type="STAFF")


def api(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


def names(resp) -> list[str]:
    return [r["name"] for r in resp.json()["results"]]


def test_zone_scope_filters_the_list(staff, grant, things):
    grant(staff, "page.vehicles", scope_type=ScopeType.OP_ZONE, scope_ids=[Z1, Z2])
    assert names(api(staff).get("/api/v1/zone-things/")) == ["a", "b"]


def test_all_scope_sees_every_row_including_unassigned_ones(staff, grant, things):
    grant(staff, "page.vehicles")
    assert names(api(staff).get("/api/v1/zone-things/")) == ["a", "b", "c", "d"]


def test_out_of_scope_object_is_404_not_403(staff, grant, things):
    grant(staff, "page.vehicles", scope_type=ScopeType.OP_ZONE, scope_ids=[Z1])
    client = api(staff)
    assert client.get(f"/api/v1/zone-things/{things['a'].pk}/").status_code == 200
    resp = client.get(f"/api/v1/zone-things/{things['c'].pk}/")
    assert resp.status_code == 404
    assert resp.json()["type"] == "not_found"


def test_ward_and_office_scopes(staff, grant, things):
    grant(staff, "page.vehicles", scope_type=ScopeType.WARD, scope_ids=[W2])
    assert names(api(staff).get("/api/v1/full-things/")) == ["b", "c"]
    other = User.objects.create_user("o@dscc.local", "pw-12345-test", user_type="STAFF")
    grant(other, "page.vehicles", scope_type=ScopeType.OFFICE, scope_ids=[O2])
    assert names(api(other).get("/api/v1/full-things/")) == ["c"]


def test_mixed_scope_types_are_united(staff, grant, things):
    grant(staff, "page.vehicles", scope_type=ScopeType.OP_ZONE, scope_ids=[Z1])
    grant(staff, "page.vehicles", scope_type=ScopeType.OFFICE, scope_ids=[O2])
    assert names(api(staff).get("/api/v1/full-things/")) == ["a", "c"]


def test_roles_with_different_scopes_for_different_permissions_do_not_mix(staff, grant, things):
    grant(staff, "page.vehicles", scope_type=ScopeType.OP_ZONE, scope_ids=[Z1])
    grant(staff, "page.map")  # ALL, but a different code
    assert names(api(staff).get("/api/v1/zone-things/")) == ["a"]


def test_a_scope_type_without_a_path_contributes_nothing(staff, grant, things):
    grant(staff, "page.vehicles", scope_type=ScopeType.OP_ZONE, scope_ids=[Z1])
    assert names(api(staff).get("/api/v1/office-things/")) == []  # fail closed
    grant(staff, "page.vehicles", scope_type=ScopeType.OFFICE, scope_ids=[O1])
    assert names(api(staff).get("/api/v1/office-things/")) == ["a", "b"]


def test_no_permission_is_403_and_a_missing_mapping_is_denied(staff, grant, things):
    assert api(staff).get("/api/v1/zone-things/").status_code == 403
    grant(staff, "page.vehicles")
    assert api(staff).get("/api/v1/unmapped-things/").status_code == 200
    assert api(staff).get(f"/api/v1/unmapped-things/{things['a'].pk}/").status_code == 403


def test_scope_queryset_helper_for_selectors(staff, grant, things):
    qs = ScopedThing.objects.order_by("name")
    assert scope_queryset(qs, staff, "page.vehicles", scope_field="op_zone_id").count() == 0
    grant(staff, "page.vehicles", scope_type=ScopeType.OP_ZONE, scope_ids=[Z3])
    result = scope_queryset(qs, staff, "page.vehicles", scope_field="op_zone_id")
    assert [t.name for t in result] == ["c"]
    # a path through a relation
    child = ScopedThing.objects.create(name="child", parent=things["c"])
    related = scope_queryset(
        ScopedThing.objects.order_by("name"),
        staff,
        "page.vehicles",
        scope_paths={"OP_ZONE": "parent__op_zone_id"},
    )
    assert [t.name for t in related] == [child.name]


def test_expired_assignment_gives_no_rows(staff, grant, things):
    grant(staff, "page.vehicles", valid_to="2020-01-01")
    assert api(staff).get("/api/v1/zone-things/").status_code == 403
