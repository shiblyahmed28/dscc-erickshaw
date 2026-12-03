"""X5.3 (ADR-X43): the interim model review is retired, so ``model.review`` leaves the registry.
``seed_roles`` never removes a grant, and a role that still holds a right nobody has cannot be
given out by an organisation administrator (permission ceiling), so this removes every role grant
and deactivates the row. Reversible: the row is reactivated and the grants of the default roles
come back. A grant an administrator had given a custom role does not."""

from django.db import migrations

CODE = "model.review"
DEFAULT_ROLES = ("super_admin", "dscc_admin", "cro", "verification_officer")


def _bump() -> None:
    try:  # cached permission sets must not keep the old grants
        from apps.iam.access import bump_global_version

        bump_global_version()
    except Exception:  # noqa: BLE001 (no cache during a bare migrate is fine)
        pass


def remove(apps, schema_editor):
    apps.get_model("iam", "RolePermission").objects.filter(permission__code=CODE).delete()
    apps.get_model("iam", "Permission").objects.filter(code=CODE).update(is_active=False)
    _bump()


def restore(apps, schema_editor):
    Role = apps.get_model("iam", "Role")
    RolePermission = apps.get_model("iam", "RolePermission")
    perm = apps.get_model("iam", "Permission").objects.filter(code=CODE).first()
    if perm is None:
        return
    perm.is_active = True
    perm.save(update_fields=["is_active"])
    for role in Role.objects.filter(code__in=DEFAULT_ROLES):
        RolePermission.objects.get_or_create(role=role, permission=perm)
    _bump()


class Migration(migrations.Migration):
    dependencies = [("iam", "0020_x41_retire_case_actions")]
    operations = [migrations.RunPython(remove, restore)]
