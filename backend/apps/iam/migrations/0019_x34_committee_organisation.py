"""X3.4: the one Committee organisation, so that an administrator can create its users."""

from django.db import connection, migrations

CODE = "COMMITTEE"


def create(apps, schema_editor):
    organisation = apps.get_model("iam", "Organisation")
    organisation.objects.get_or_create(
        code=CODE, defaults={"kind": "COMMITTEE", "name_bn": "কমিটি", "name_en": "Committee"}
    )


def remove(apps, schema_editor):
    """The committee organisation goes, with raw SQL and not with ``org.delete()``.

    The ORM's delete collects the references of the organisation across every app (the licences
    of a manufacturer, the fees of a treasury, the reports of a committee) to honour the PROTECT
    on those foreign keys. Every one of those apps depends on an iam migration *after* this one,
    so by the time this reverse runs Django has already unapplied them and dropped their tables.
    The collector would then ask a table that is no longer there ("relation licensing_licence
    does not exist"). The delete is scoped to this app's own table, so nothing outside iam is
    touched — and nothing outside iam can still point at the organisation, because those tables
    are gone by now.
    """
    organisation = apps.get_model("iam", "Organisation")
    user = apps.get_model("iam", "User")
    org = organisation.objects.filter(code=CODE, kind="COMMITTEE").first()
    if org is None or user.objects.filter(organisation=org).exists():
        return
    with connection.cursor() as cur:
        cur.execute("DELETE FROM iam_organisation WHERE id = %s", [org.pk])


class Migration(migrations.Migration):
    dependencies = [("iam", "0018_x34_committee_role_trigger")]
    operations = [migrations.RunPython(create, remove)]
