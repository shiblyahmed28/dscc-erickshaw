from django.db import migrations


def backfill(apps, schema_editor):
    """Existing plate tokens target their registration's vehicle."""
    QrToken = apps.get_model("fleet", "QrToken")
    for token in QrToken.objects.filter(target_id__isnull=True).select_related("registration"):
        if token.registration_id is not None:
            token.target_id = token.registration.vehicle_id
            token.save(update_fields=["target_id"])


class Migration(migrations.Migration):
    dependencies = [("fleet", "0005_r22_qr_targets")]
    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]
