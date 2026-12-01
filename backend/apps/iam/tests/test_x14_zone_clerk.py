"""X1.4: the ``zone_clerk_*`` migration moves their users to ``data_entry_operator`` and removes
only those roles."""

from importlib import import_module

import pytest
from django.apps import apps
from django.core.management import call_command

from apps.iam.models import Role, UserRole

pytestmark = pytest.mark.django_db
migration = import_module("apps.iam.migrations.0014_x14_remove_zone_clerk_roles")


def role(code, **over):
    return Role.objects.create(code=code, name_bn="ক", name_en=code, rank=1, **over)


def test_users_move_with_their_scope_and_only_zone_clerk_roles_go(django_user_model):
    call_command("seed_permissions", verbosity=0)
    call_command("seed_roles", verbosity=0)
    junk, kept = role("zone_clerk_abc123"), role("my_own_role")
    user = django_user_model.objects.create_user("z@dscc.local", "pw-12345-test")
    UserRole.objects.create(user=user, role=junk)
    migration.remove_roles(apps, None)
    assert not Role.objects.filter(code__startswith="zone_clerk_").exists()
    assert Role.objects.filter(pk=kept.pk).exists()
    assert list(UserRole.objects.filter(user=user).values_list("role__code", "scope_type")) == [
        ("data_entry_operator", "ALL")
    ]


def test_without_the_target_role_nothing_is_lost(django_user_model):
    junk = role("zone_clerk_def456")
    user = django_user_model.objects.create_user("y@dscc.local", "pw-12345-test")
    UserRole.objects.create(user=user, role=junk)
    Role.objects.filter(code="data_entry_operator").delete()
    migration.remove_roles(apps, None)
    assert UserRole.objects.get(user=user).role_id == junk.pk
