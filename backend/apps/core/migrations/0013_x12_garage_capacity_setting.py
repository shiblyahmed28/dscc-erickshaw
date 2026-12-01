"""X1.2: GARAGE_BLOCK_AT_CAPACITY moves to the garage settings group and is on by default.

Only the value the seed wrote is changed; a version an administrator saved keeps its value."""

from django.db import migrations

CODE = "GARAGE_BLOCK_AT_CAPACITY"


def forward(apps, schema_editor):
    rows = apps.get_model("core", "Setting").objects.filter(code=CODE)
    rows.update(group="garage")
    rows.filter(reason="initial value").update(value=True)


def backward(apps, schema_editor):
    rows = apps.get_model("core", "Setting").objects.filter(code=CODE)
    rows.update(group="licence")
    rows.filter(reason="initial value").update(value=False)


class Migration(migrations.Migration):
    dependencies = [("core", "0012_alter_file_purpose")]

    operations = [migrations.RunPython(forward, backward)]
