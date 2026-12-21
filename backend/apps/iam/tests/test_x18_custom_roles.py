"""X18 W04: a custom role is built, narrowed, widened and deleted through the API; the change
reaches the holder on their next request (same session), the menu (``/iam/me/`` permissions)
matches what the API allows, a user with two roles holds both, and each change is audited."""

import pytest
from rest_framework.test import APIClient

from apps.core.models import AuditLog
from apps.iam.models import Role
from apps.iam.tests.conftest import rbac  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db
R = "/api/v1/iam/roles/"
ME = "/api/v1/iam/me/"
VEHICLES = "/api/v1/fleet/vehicles/"  # needs page.vehicles


@pytest.fixture
def admin(make_actor, kc):
    return make_actor("dscc_admin")


def _client(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


def _menu(user) -> set[str]:
    return set(_client(user).get(ME).json()["permissions"])


def test_a_custom_role_is_narrowed_and_widened_and_the_holder_feels_it_at_once(
    admin,
    make_actor,
    kc,
):
    boss = _client(admin)
    made = boss.post(
        R,
        {
            "code": "x18_viewer",
            "name_bn": "পরীক্ষা",
            "name_en": "X18 viewer",
            "organisation_kind": "DSCC",
            "permissions": ["page.vehicles", "page.owners"],
        },
        format="json",
    )
    assert made.status_code == 201, made.content[:200]
    role = Role.objects.get(code="x18_viewer")
    holder = make_actor("data_entry_operator")
    holder.role_assignments.all().delete()
    assert boss.post(
        f"/api/v1/iam/users/{holder.pk}/roles/", {"role_id": str(role.pk)}, format="json"
    ).status_code in (200, 201)
    me = _client(holder)
    assert _menu(holder) == {"page.vehicles", "page.owners"}
    assert me.get(VEHICLES).status_code == 200

    narrow = boss.put(f"{R}{role.pk}/permissions/", {"codes": ["page.owners"]}, format="json")
    assert narrow.status_code == 200, narrow.content[:200]
    assert _menu(holder) == {"page.owners"}  # the menu follows at once ...
    assert me.get(VEHICLES).status_code == 403  # ... and so does the API, in the same session

    boss.put(
        f"{R}{role.pk}/permissions/", {"codes": ["page.owners", "page.vehicles"]}, format="json"
    )
    assert me.get(VEHICLES).status_code == 200

    actions = set(AuditLog.objects.filter(entity_id=str(role.pk)).values_list("action", flat=True))
    assert len(actions) >= 1
    assert AuditLog.objects.filter(entity_id=str(role.pk)).count() >= 3  # create, narrow, widen


def test_a_user_with_two_roles_holds_both_and_losing_one_keeps_the_other(
    admin,
    make_actor,
    kc,
):
    holder = make_actor("data_entry_operator")
    other = make_actor("auditor")
    both = _menu(holder) | _menu(other)
    boss = _client(admin)
    auditor_role = Role.objects.get(code="auditor")
    assert boss.post(
        f"/api/v1/iam/users/{holder.pk}/roles/", {"role_id": str(auditor_role.pk)}, format="json"
    ).status_code in (200, 201)
    assert _menu(holder) == both
    assignment = holder.role_assignments.get(role=auditor_role)
    assert boss.delete(f"/api/v1/iam/users/{holder.pk}/roles/{assignment.pk}/").status_code in (
        200,
        204,
    )
    assert _menu(holder) == _menu(make_actor("data_entry_operator"))


def test_a_role_in_use_cannot_be_deleted_and_an_unused_one_can(admin, make_actor, kc):
    boss = _client(admin)
    for code in ("x18_used", "x18_free"):
        assert boss.post(
            R,
            {"code": code, "name_bn": "ক", "name_en": code, "organisation_kind": "DSCC",
             "permissions": ["page.owners"]},
            format="json",
        ).status_code == 201  # fmt: skip
    used = Role.objects.get(code="x18_used")
    holder = make_actor("data_entry_operator")
    boss.post(f"/api/v1/iam/users/{holder.pk}/roles/", {"role_id": str(used.pk)}, format="json")
    assert boss.delete(f"{R}{used.pk}/").status_code in (400, 409, 422)
    assert Role.objects.filter(code="x18_used").exists()
    free = Role.objects.get(code="x18_free")
    assert boss.delete(f"{R}{free.pk}/").status_code in (200, 204)
    assert not Role.objects.filter(code="x18_free").exists()


def test_a_clerk_cannot_make_or_change_a_role(make_actor, kc):
    clerk = _client(make_actor("data_entry_operator"))
    assert (
        clerk.post(
            R, {"code": "x18_bad", "name_bn": "ক", "name_en": "x"}, format="json"
        ).status_code
        == 403
    )
    operator = Role.objects.get(code="data_entry_operator")
    assert (
        clerk.put(f"{R}{operator.pk}/permissions/", {"codes": []}, format="json").status_code == 403
    )
    assert not Role.objects.filter(code="x18_bad").exists()
