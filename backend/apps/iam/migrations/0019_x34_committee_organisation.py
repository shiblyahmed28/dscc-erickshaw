"""X3.4: the one Committee organisation, so that an administrator can create its users."""

from django.db import migrations

CODE = "COMMITTEE"


def create(apps, schema_editor):
    organisation = apps.get_model("iam", "Organisation")
    organisation.objects.get_or_create(
        code=CODE, defaults={"kind": "COMMITTEE", "name_bn": "কমিটি", "name_en": "Committee"}
    )


def remove(apps, schema_editor):
    organisation = apps.get_model("iam", "Organisation")
    user = apps.get_model("iam", "User")
    org = organisation.objects.filter(code=CODE, kind="COMMITTEE").first()
    if org is not None and not user.objects.filter(organisation=org).exists():
        org.delete()


class Migration(migrations.Migration):
    dependencies = [("iam", "0018_x34_committee_role_trigger")]
    operations = [migrations.RunPython(create, remove)]
