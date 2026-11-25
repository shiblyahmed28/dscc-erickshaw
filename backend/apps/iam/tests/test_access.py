import uuid
from datetime import date, timedelta

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.management import call_command

from apps.iam import access
from apps.iam.enums import ScopeType
from apps.iam.models import Permission, Role, RolePermission, UserRole
from apps.iam.selectors import ALL_SCOPE, Scope, effective_access, has_permission

pytestmark = pytest.mark.django_db
TODAY = date(2026, 11, 20)


@pytest.fixture
def user(django_user_model):
    return django_user_model.objects.create_user("u@dscc.local", "pw-12345-test", user_type="STAFF")


def test_a_user_without_roles_has_nothing(user):
    assert effective_access(user).permissions == frozenset()
    assert not has_permission(user, "page.dashboard")


@pytest.mark.parametrize("who", ["anonymous", "inactive", "citizen"])
def test_only_active_staff_get_access(grant, django_user_model, who):
    # W1.1: the database refuses a role for a user of the CITIZEN organisation, so the citizen case
    # is a staff user that is turned into a citizen in memory
    user = django_user_model.objects.create_user(f"{who}@example.com", "pw-12345-test")
    grant(user, "page.dashboard")
    if who == "citizen":
        user.user_type = "CITIZEN"
    if who == "inactive":
        user.is_active = False
    subject = AnonymousUser() if who == "anonymous" else user
    assert effective_access(subject).permissions == frozenset()


def test_permissions_are_the_union_of_roles(user, grant):
    grant(user, "page.dashboard", "page.map")
    grant(user, "page.map", "page.users")
    assert effective_access(user).permissions == {"page.dashboard", "page.map", "page.users"}


def test_scopes_are_united_per_type_and_all_dominates(user, grant):
    z1, z2, w1 = (str(uuid.uuid4()) for _ in range(3))
    grant(user, "page.vehicles", scope_type=ScopeType.OP_ZONE, scope_ids=[z1])
    grant(user, "page.vehicles", scope_type=ScopeType.OP_ZONE, scope_ids=[z2])
    grant(user, "page.vehicles", scope_type=ScopeType.WARD, scope_ids=[w1])
    scopes = effective_access(user).scopes_for("page.vehicles")
    assert scopes == (
        Scope(ScopeType.OP_ZONE, frozenset({z1, z2})),
        Scope(ScopeType.WARD, frozenset({w1})),
    )
    grant(user, "page.vehicles")  # ALL
    assert effective_access(user).scopes_for("page.vehicles") == (ALL_SCOPE,)
    assert effective_access(user).is_all("page.vehicles")


def test_a_scope_applies_only_to_the_codes_of_its_role(user, grant):
    zone = str(uuid.uuid4())
    grant(user, "page.vehicles", scope_type=ScopeType.OP_ZONE, scope_ids=[zone])
    grant(user, "page.map")
    access_ = effective_access(user)
    assert access_.scopes_for("page.map") == (ALL_SCOPE,)
    assert access_.scopes_for("page.vehicles")[0].ids == {zone}


def test_validity_dates_are_respected(user, grant):
    grant(user, "page.users", valid_from=TODAY + timedelta(days=1))  # not yet
    grant(user, "page.roles", valid_to=TODAY - timedelta(days=1))  # expired
    grant(user, "page.audit", valid_from=TODAY, valid_to=TODAY)  # exactly today
    grant(
        user, "page.map", valid_from=TODAY - timedelta(days=5), valid_to=TODAY + timedelta(days=5)
    )
    assert effective_access(user, today=TODAY).permissions == {"page.audit", "page.map"}
    assert "page.users" in effective_access(user, today=TODAY + timedelta(days=1)).permissions
    assert "page.roles" not in effective_access(user, today=TODAY).permissions


def test_inactive_roles_and_permissions_grant_nothing(user, grant):
    assignment = grant(user, "page.users", "page.roles")
    Permission.objects.filter(code="page.roles").update(is_active=False)
    Role.objects.filter(pk=assignment.role_id).update(is_active=True)
    assert effective_access(user, today=TODAY).permissions == {"page.users"}
    Role.objects.filter(pk=assignment.role_id).update(is_active=False)
    assert effective_access(user, today=TODAY).permissions == frozenset()


def test_super_admin_holds_every_active_permission_with_all_scope(user):
    call_command("seed_permissions")
    call_command("seed_roles")
    Permission.objects.filter(code="page.map").update(is_active=False)
    UserRole.objects.create(user=user, role=Role.objects.get(code="super_admin"))
    result = effective_access(user)
    assert "page.map" not in result.permissions
    assert result.permissions == frozenset(
        Permission.objects.filter(is_active=True).values_list("code", flat=True)
    )
    assert all(result.scopes_for(c) == (ALL_SCOPE,) for c in result.permissions)


def test_super_admin_ignores_a_narrow_scope_on_the_assignment(user):
    call_command("seed_permissions")
    call_command("seed_roles")
    UserRole.objects.create(
        user=user,
        role=Role.objects.get(code="super_admin"),
        scope_type=ScopeType.OFFICE,
        scope_ids=[uuid.uuid4()],
    )
    assert effective_access(user).is_all("user.manage")


def test_result_is_cached_and_invalidated_by_the_user_version(
    user, grant, django_assert_num_queries
):
    grant(user, "page.users")
    assert effective_access(user).permissions == {"page.users"}
    with django_assert_num_queries(0):  # served from the cache
        effective_access(user)
    grant(user, "page.roles")  # bumps this user's version
    assert effective_access(user).permissions == {"page.users", "page.roles"}


def test_changes_are_stale_until_a_version_is_bumped(user, grant):
    assignment = grant(user, "page.users")
    effective_access(user)
    RolePermission.objects.filter(role=assignment.role).delete()  # no bump on purpose
    assert effective_access(user).permissions == {"page.users"}
    access.bump_global_version()  # what role and permission services do
    assert effective_access(user).permissions == frozenset()


def test_one_users_bump_does_not_invalidate_another(user, grant, django_user_model):
    other = django_user_model.objects.create_user(
        "o@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(user, "page.users")
    effective_access(user)
    access.bump_user_version(other.pk)
    key_before = access.cache_key(user.pk)
    access.bump_user_version(other.pk)
    assert access.cache_key(user.pk) == key_before
