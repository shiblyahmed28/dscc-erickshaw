"""Schedule I item 9 (W5.3): the old education values map onto the new list."""

from django.db import migrations

FORWARD = {"PRIMARY": "PSC", "BACHELOR": "HONOURS"}
BACKWARD = {"PSC": "PRIMARY", "HONOURS": "BACHELOR", "PHD": "MASTERS"}


def _apply(mapping):
    def run(apps, schema_editor):
        Person = apps.get_model("person", "Person")
        for old, new in mapping.items():
            Person.objects.filter(education=old).update(education=new)

    return run


class Migration(migrations.Migration):
    dependencies = [("person", "0006_w53_education_list")]

    operations = [migrations.RunPython(_apply(FORWARD), _apply(BACKWARD))]
