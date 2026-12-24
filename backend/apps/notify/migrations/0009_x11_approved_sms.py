"""X11, I-55: the approval text message asked for a payment, although every fee is paid before the
final approval. Only the stored default is changed; a text an administrator edited stays."""

from django.db import migrations

OLD = "App {{ application_no }} approved. Pay in the portal."
NEW = "App {{ application_no }} approved."


def _swap(apps, old, new):
    rows = apps.get_model("notify", "Template").objects.filter(
        event_code="application.approved", channel="SMS", is_edited=False
    )
    rows.filter(body_en=old).update(body_en=new)
    rows.filter(body_bn=old).update(body_bn=new)


def forwards(apps, schema_editor):
    _swap(apps, OLD, NEW)


def backwards(apps, schema_editor):
    _swap(apps, NEW, OLD)


class Migration(migrations.Migration):
    dependencies = [("notify", "0008_x90_licence_note")]
    operations = [migrations.RunPython(forwards, backwards)]
