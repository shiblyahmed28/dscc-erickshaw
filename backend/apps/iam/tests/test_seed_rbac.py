import io

import pytest
from django.core.management import call_command
from django.db import IntegrityError, transaction

from apps.iam.enums import ScopeType
from apps.iam.models import Office, Permission, Role, RolePermission, UserRole
from apps.iam.registry import DEFAULT_ROLES, PERMISSIONS

pytestmark = pytest.mark.django_db


def run(*cmd, **kw) -> str:
    out = io.StringIO()
    call_command(*cmd, stdout=out, **kw)
    return out.getvalue()


@pytest.fixture
def seeded():
    run("seed_permissions")
    run("seed_roles")


def test_seed_permissions_creates_the_catalogue_and_is_idempotent():
    assert run("seed_permissions").strip() == (
        f"seed_permissions: {len(PERMISSIONS)} created, 0 updated, 0 deactivated"
    )
    assert Permission.objects.count() == len(PERMISSIONS)
    assert (
        run("seed_permissions").strip() == "seed_permissions: 0 created, 0 updated, 0 deactivated"
    )


def test_codes_removed_from_the_registry_are_deactivated_not_deleted(seeded):
    Permission.objects.create(
        code="old.removed", module="x", kind="ACTION", name_bn="ক", name_en="x"
    )
    assert "1 deactivated" in run("seed_permissions")
    assert Permission.objects.get(code="old.removed").is_active is False


def test_a_code_that_returns_to_the_registry_is_reactivated(seeded):
    Permission.objects.filter(code="page.dashboard").update(is_active=False)
    assert "1 updated" in run("seed_permissions")
    assert Permission.objects.get(code="page.dashboard").is_active is True


def test_seed_roles_creates_the_system_roles(seeded):
    # X10.1: 24 default roles (the Reviewer was merged into the Officer)
    assert Role.objects.count() == len(DEFAULT_ROLES) == 24
    assert Role.objects.filter(is_system=True).count() == 24
    for definition in DEFAULT_ROLES:
        role = Role.objects.get(code=definition.code)
        assert role.rank == definition.rank
        assert set(role.role_permissions.values_list("permission__code", flat=True)) == set(
            definition.permissions
        )


def test_reseeding_keeps_admin_edits(seeded):
    operator = Role.objects.get(code="data_entry_operator")
    RolePermission.objects.filter(role=operator, permission__code="payment.record_counter").delete()
    operator.rank = 15
    operator.save()
    out = run("seed_roles")
    assert "0 created" in out and "0 reset" in out
    operator.refresh_from_db()
    assert operator.rank == 15
    assert not operator.role_permissions.filter(permission__code="payment.record_counter").exists()


def test_reset_defaults_restores_system_roles(seeded):
    operator = Role.objects.get(code="data_entry_operator")
    RolePermission.objects.filter(role=operator, permission__code="payment.record_counter").delete()
    perm = Permission.objects.get(code="page.users")
    RolePermission.objects.create(role=operator, permission=perm)
    operator.rank = 15
    operator.save()
    assert f"{len(DEFAULT_ROLES)} reset" in run("seed_roles", reset_defaults=True)
    operator.refresh_from_db()
    assert operator.rank == 10
    codes = set(operator.role_permissions.values_list("permission__code", flat=True))
    assert "payment.record_counter" in codes and "page.users" not in codes


def test_add_missing_gives_system_roles_new_default_permissions_and_removes_nothing(seeded):
    reviewer = Role.objects.get(code="officer")
    RolePermission.objects.filter(role=reviewer, permission__code="chassis.view").delete()
    extra = Permission.objects.get(code="page.users")
    RolePermission.objects.create(role=reviewer, permission=extra)  # an admin's own addition
    assert "0 grants added to super_admin and dscc_admin" in run(
        "seed_roles"
    )  # plain re-seed leaves it alone
    assert not reviewer.role_permissions.filter(permission__code="chassis.view").exists()
    run("seed_roles", add_missing=True)
    codes = set(reviewer.role_permissions.values_list("permission__code", flat=True))
    assert "chassis.view" in codes and "page.users" in codes  # added back; nothing was removed


def test_super_admin_and_admin_always_receive_new_permissions(seeded):
    extra = Permission.objects.create(
        code="future.thing", module="x", kind="ACTION", name_bn="ক", name_en="x"
    )
    assert "2 grants added to super_admin and dscc_admin" in run("seed_roles")  # one each
    sa = Role.objects.get(code="super_admin")
    assert sa.role_permissions.filter(permission=extra).exists()
    assert Role.objects.get(code="dscc_admin").role_permissions.filter(permission=extra).exists()


def test_seed_offices_is_idempotent():
    assert run("seed_offices").strip() == "seed_offices: 5 created, 0 zone links set"
    assert run("seed_offices").strip() == "seed_offices: 0 created, 0 zone links set"
    assert Office.objects.get(code="HQ").is_sample is False
    assert Office.objects.filter(is_sample=True).count() == 4


def test_seed_all_runs_everything_twice_without_changes():
    run("seed_all")
    second = run("seed_all")
    assert "seed_permissions: 0 created, 0 updated, 0 deactivated" in second
    assert "seed_roles: 0 created, 0 reset, 0 grants added to super_admin and dscc_admin" in second
    assert "seed_offices: 0 created, 0 zone links set" in second


def test_user_role_scope_constraints(django_user_model):
    run("seed_permissions")
    run("seed_roles")
    user = django_user_model.objects.create_user("u@example.com")
    role = Role.objects.get(code="data_entry_operator")
    import uuid

    def make(**kw):
        with transaction.atomic():
            return UserRole.objects.create(user=user, role=role, **kw)

    make(scope_type=ScopeType.ALL, scope_ids=[])
    make(scope_type=ScopeType.OFFICE, scope_ids=[uuid.uuid4()])
    with pytest.raises(IntegrityError):  # ALL must not list ids
        make(scope_type=ScopeType.ALL, scope_ids=[uuid.uuid4()])
    with pytest.raises(IntegrityError):  # a narrowed scope needs at least one id
        make(scope_type=ScopeType.OP_ZONE, scope_ids=[])
    with pytest.raises(IntegrityError):  # period must not end before it starts
        make(scope_type=ScopeType.ALL, valid_from="2026-12-01", valid_to="2026-11-01")


def test_admin_and_super_admin_always_hold_every_permission():
    from apps.iam.models import Permission, Role

    run("seed_permissions")
    run("seed_roles")
    from apps.iam.registry import DSCC_EXCLUDED

    total = Permission.objects.filter(is_active=True).count()
    assert Role.objects.get(code="super_admin").permissions.count() == total
    # W1.2: the DSCC administrator holds all but the Police and System settings
    assert Role.objects.get(code="dscc_admin").permissions.count() == total - len(DSCC_EXCLUDED)
    admin = Role.objects.get(code="dscc_admin")
    admin.permissions.remove(*admin.permissions.all()[:3])
    run("seed_roles")  # a plain re-seed restores what admin lost
    assert admin.permissions.count() == total - len(DSCC_EXCLUDED)


@pytest.mark.django_db
def test_every_seeded_role_covers_all_zones_by_default():
    """The human, 2026-12-08: a role gets all zones; limiting it to zones is optional."""
    from django.core.management import call_command

    from apps.iam.enums import ScopeType
    from apps.iam.models import Role

    call_command("seed_permissions", verbosity=0)
    call_command("seed_roles", verbosity=0)
    narrowed = Role.objects.exclude(default_scope_type=ScopeType.ALL)
    assert not list(narrowed.values_list("code", flat=True))
    assert Role.objects.filter(code__in=["cro", "officer"]).count() == 2
