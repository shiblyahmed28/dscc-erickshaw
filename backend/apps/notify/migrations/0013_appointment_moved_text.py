"""The text about a moved appointment said "New time: 26 Dec 2026 at 23:30." and not of what
(B-151). A row an administrator edited is left alone."""

from django.db import migrations

OLD = "New time: {{ scheduled_on }} at {{ start_time }}."
NEW = "{{ purpose }} moved to {{ scheduled_on }} at {{ start_time }}."


def _swap(apps, old, new):
    rows = apps.get_model("notify", "Template").objects.filter(
        event_code="appointment.changed", channel="SMS", is_edited=False
    )
    rows.filter(body_en=old).update(body_en=new)
    rows.filter(body_bn=old).update(body_bn=new)


def forward(apps, schema_editor):
    _swap(apps, OLD, NEW)


def backward(apps, schema_editor):
    _swap(apps, NEW, OLD)


class Migration(migrations.Migration):
    dependencies = [("notify", "0012_exam_result_texts")]
    operations = [migrations.RunPython(forward, backward)]
