"""P3.5 default grants for databases seeded earlier: the counter ``officer`` may start a transfer or
a cancellation, and ``admin`` may decide appeals (the rank rule still applies). Only adds grants
that are missing and only when the role and permission rows exist; a fresh database gets the same
grants from ``seed_roles``. Reversible: removes exactly these grants."""

from django.db import migrations

GRANTS = {
    "officer": ["registration.transfer", "registration.cancel"],
    "admin": ["appeal.decide"],
}


def add_grants(apps, schema_editor):
    Role = apps.get_model("iam", "Role")
    Permission = apps.get_model("iam", "Permission")
    RolePermission = apps.get_model("iam", "RolePermission")
    for role_code, codes in GRANTS.items():
        role = Role.objects.filter(code=role_code).first()
        if role is None:
            continue
        for code in codes:
            perm = Permission.objects.filter(code=code).first()
            if perm is not None:
                RolePermission.objects.get_or_create(role=role, permission=perm)


def remove_grants(apps, schema_editor):
    RolePermission = apps.get_model("iam", "RolePermission")
    for role_code, codes in GRANTS.items():
        RolePermission.objects.filter(role__code=role_code, permission__code__in=codes).delete()


class Migration(migrations.Migration):
    dependencies = [("iam", "0005_user_person_link")]
    operations = [migrations.RunPython(add_grants, remove_grants)]
