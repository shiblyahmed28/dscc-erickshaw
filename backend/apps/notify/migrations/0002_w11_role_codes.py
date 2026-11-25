"""W1.1: notification audiences name roles by code; the Revision R codes became the W codes."""

from django.db import migrations

RENAMED = {"reviewer": "verification_officer", "approver": "cro"}


def _rename(apps, mapping):
    rule = apps.get_model("notify", "EventRule")
    for old, new in mapping.items():
        for row in rule.objects.filter(audience=f"ZONE_ROLE:{old}"):
            row.audience = f"ZONE_ROLE:{new}"
            row.save(update_fields=["audience"])


def forwards(apps, schema_editor):
    _rename(apps, RENAMED)


def backwards(apps, schema_editor):
    _rename(apps, {new: old for old, new in RENAMED.items()})


class Migration(migrations.Migration):
    dependencies = [("notify", "0001_notification_models")]
    operations = [migrations.RunPython(forwards, backwards)]
