"""X7.3: the demo garages and charging points get their licences.

A garage is created only by a licence (REVISION_X §2 item 6), so the demo places that the seed
made **by hand** need a licence too — otherwise they cannot be picked in a registration (the
picker needs a live licence, REVISION_X §8.6) and the demo breaks.

The licences are made by ``apps.geo.licensing_adoption``, which is written against an app
registry: the migration passes its historical models and a test passes the live ones. Every
licence it writes carries the reference ``GEO_PLACE:<KIND>:<id>``, so running it twice does
nothing the second time and the reverse finds exactly these rows.

The demo places have no owner, and a garage licence needs a **person** as its holder
(``licensing_person_kinds_have_person``), so a **demo owner** is made for them: one person,
reused by every demo place that needs one.
"""

from django.db import migrations


def forward(apps, schema_editor):
    from apps.geo import licensing_adoption

    licensing_adoption.adopt_places(apps)


def backward(apps, schema_editor):
    from apps.geo import licensing_adoption

    licensing_adoption.forget_adopted(apps)


class Migration(migrations.Migration):
    dependencies = [
        ("geo", "0009_garage_licence_columns"),
        ("licensing", "0008_x63_map_legacy_driver_licences"),
    ]

    operations = [
        migrations.RunPython(forward, backward),
    ]
