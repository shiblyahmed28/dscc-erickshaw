from django.db import migrations


def drop_document_view(apps, schema_editor):
    """The manufacturer roles inherited `document.view` (read the documents and photos of DSCC and
    the citizens). Roles that were already seeded keep the grant otherwise; the reverse does not
    give it back."""
    apps.get_model("iam", "RolePermission").objects.filter(
        role__code__in=["manufacturer_admin", "manufacturer_user"],
        permission__code="document.view",
    ).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("fleet", "0014_w42_chassis_review"),
        ("iam", "0011_w21_otp_citizen_phone"),
    ]

    operations = [migrations.RunPython(drop_document_view, migrations.RunPython.noop)]
