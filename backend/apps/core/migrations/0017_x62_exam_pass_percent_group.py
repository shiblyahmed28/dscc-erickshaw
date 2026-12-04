"""X6.2: DL_EXAM_PASS_PERCENT moves to the driving settings group.

The driving exam's pass mark sat in the licence group next to the committee's quorum, because the
X3.3 checklist engine was built first and the setting was registered with it. Every other ``DL_``
setting is a driving one, so an administrator looking for the driving rules found the pass mark
elsewhere.

Only the **group** moves — a group is a UI grouping, and the checklist engine reads the setting by
its key. The value, the reason and everything an administrator saved are untouched."""

from django.db import migrations

CODE = "DL_EXAM_PASS_PERCENT"


def forward(apps, schema_editor):
    apps.get_model("core", "Setting").objects.filter(code=CODE).update(group="driving")


def backward(apps, schema_editor):
    apps.get_model("core", "Setting").objects.filter(code=CODE).update(group="licence")


class Migration(migrations.Migration):

    dependencies = [("core", "0016_alter_file_purpose")]

    operations = [migrations.RunPython(forward, backward)]
