"""X1.4: remove the leftover ``zone_clerk_*`` custom roles (made by the old browser test). Their
assignments move, with the same scope and dates, to the counter role ``data_entry_operator``
(the role they were copied from), then the role rows go. System roles are never touched. Not
undone on reverse: the removed roles were test leftovers."""

from django.db import migrations

PREFIX, TARGET = "zone_clerk_", "data_entry_operator"


def remove_roles(apps, schema_editor):
    Role = apps.get_model("iam", "Role")
    UserRole = apps.get_model("iam", "UserRole")
    RolePermission = apps.get_model("iam", "RolePermission")
    junk = Role.objects.filter(code__startswith=PREFIX, is_system=False)
    if not junk.exists():
        return
    assigned = UserRole.objects.filter(role__in=junk)
    if assigned.exists():
        target = Role.objects.filter(code=TARGET).first()
        if target is None:  # roles not seeded: keep everything rather than lose an assignment
            return
        assigned.update(role=target)
    RolePermission.objects.filter(role__in=junk).delete()
    junk.delete()
    try:  # cached permission sets must not keep the removed roles
        from apps.iam.access import bump_global_version

        bump_global_version()
    except Exception:  # noqa: BLE001 (no cache during a bare migrate is fine)
        pass


class Migration(migrations.Migration):
    dependencies = [("iam", "0013_x13_case_officer_no_settings")]
    operations = [migrations.RunPython(remove_roles, migrations.RunPython.noop)]
