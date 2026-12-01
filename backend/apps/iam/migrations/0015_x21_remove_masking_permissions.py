"""X2.1 (ADR-X01): no masking, so the field permissions ``person.view_full_nid`` and
``person.view_mobile`` are gone from the registry. ``seed_roles`` never removes a grant and
``seed_permissions`` only deactivates a removed code, so this migration removes every role grant of
the two and deactivates the permission rows. Reversible: the rows are reactivated and the default
grants come back (super_admin, dscc_admin, verification_officer, officer for both; police_viewer
and collection_desk for the NID one)."""

from django.db import migrations

CODES = ("person.view_full_nid", "person.view_mobile")
DEFAULT_GRANTS = {
    "person.view_full_nid": (
        "super_admin",
        "dscc_admin",
        "verification_officer",
        "officer",
        "police_viewer",
        "collection_desk",
    ),
    "person.view_mobile": ("super_admin", "dscc_admin", "verification_officer", "officer"),
}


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
    for code, roles in DEFAULT_GRANTS.items():
        perm = Permission.objects.filter(code=code).first()
        if perm is None:
            continue
        perm.is_active = True
        perm.save(update_fields=["is_active"])
        for role in Role.objects.filter(code__in=roles):
            RolePermission.objects.get_or_create(role=role, permission=perm)
    _bump()


class Migration(migrations.Migration):
    dependencies = [("iam", "0014_x14_remove_zone_clerk_roles")]
    operations = [migrations.RunPython(remove, restore)]
