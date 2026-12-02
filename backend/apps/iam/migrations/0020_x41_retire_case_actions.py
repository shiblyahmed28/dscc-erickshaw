"""X4.1 (ADR-X37): ``case.action_suspend`` and ``case.action_fine`` were never enforced (a case
suspends through ``registration.suspend_for_case`` and the fine comes from the offence), so they
leave the registry. ``seed_roles`` never removes a grant, so this removes every role grant of the
two and deactivates the rows. Reversible: the rows are reactivated and the case officer's and the
administrators' grants come back. A grant an administrator had given a custom role does not."""

from django.db import migrations

CODES = ("case.action_suspend", "case.action_fine")
DEFAULT_ROLES = ("super_admin", "dscc_admin", "police_admin", "case_officer")


def _bump() -> None:
    try:  # cached permission sets must not keep the old grants
        from apps.iam.access import bump_global_version

        bump_global_version()
    except Exception:  # noqa: BLE001 (no cache during a bare migrate is fine)
        pass


def remove(apps, schema_editor):
    Permission = apps.get_model("iam", "Permission")
    RolePermission = apps.get_model("iam", "RolePermission")
    RolePermission.objects.filter(permission__code__in=CODES).delete()
    Permission.objects.filter(code__in=CODES).update(is_active=False)
    _bump()


def restore(apps, schema_editor):
    Role = apps.get_model("iam", "Role")
    Permission = apps.get_model("iam", "Permission")
    RolePermission = apps.get_model("iam", "RolePermission")
    for code in CODES:
        perm = Permission.objects.filter(code=code).first()
        if perm is None:
            continue
        perm.is_active = True
        perm.save(update_fields=["is_active"])
        for role in Role.objects.filter(code__in=DEFAULT_ROLES):
            RolePermission.objects.get_or_create(role=role, permission=perm)
    _bump()


class Migration(migrations.Migration):
    dependencies = [("iam", "0019_x34_committee_organisation")]
    operations = [migrations.RunPython(remove, restore)]
