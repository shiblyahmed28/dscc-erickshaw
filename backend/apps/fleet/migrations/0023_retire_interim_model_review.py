"""X5.3 retires the interim model review (X1.1 S3): a model still waiting for it can never be
decided, so it becomes WITHDRAWN. The company applies for it again (a model-approval
application reuses the row). Reversing does nothing: which rows were pending is not kept."""

from django.db import migrations


def withdraw_pending(apps, schema_editor):
    apps.get_model("fleet", "ApprovedModel").objects.filter(status="PENDING").update(
        status="WITHDRAWN"
    )


class Migration(migrations.Migration):
    dependencies = [("fleet", "0022_manufacturer_suspended_for_expiry")]

    operations = [migrations.RunPython(withdraw_pending, migrations.RunPython.noop)]
