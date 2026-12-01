"""X1.3: only administrators change master settings (AGENTS.md hard rule 21). The ``case_officer``
default role no longer holds ``settings.police.enforcement`` (the offence fines live there now);
the police administrator keeps it. ``seed_roles`` never removes a grant, so databases seeded
earlier lose it here. Reversible: the grant comes back."""

from django.db import migrations

ROLE, CODE = "case_officer", "settings.police.enforcement"


def _bump() -> None:
    try:  # cached permission sets must not keep the old grant
        from apps.iam.access import bump_global_version

        bump_global_version()
    except Exception:  # noqa: BLE001 (no cache during a bare migrate is fine)
        pass


def remove_grant(apps, schema_editor):
    RolePermission = apps.get_model("iam", "RolePermission")
    RolePermission.objects.filter(role__code=ROLE, permission__code=CODE).delete()
    _bump()


def restore_grant(apps, schema_editor):
    Role = apps.get_model("iam", "Role")
    Permission = apps.get_model("iam", "Permission")
    RolePermission = apps.get_model("iam", "RolePermission")
    role = Role.objects.filter(code=ROLE).first()
    perm = Permission.objects.filter(code=CODE).first()
    if role is not None and perm is not None:
        RolePermission.objects.get_or_create(role=role, permission=perm)
    _bump()


class Migration(migrations.Migration):
    dependencies = [("iam", "0012_w72_handover")]
    operations = [migrations.RunPython(remove_grant, restore_grant)]
