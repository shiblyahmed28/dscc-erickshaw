"""XR-2: a mapped old driver card keeps its own last day, and an expired one is not ACTIVE.

``0008`` mapped every W9.2 driver card to a DRIVING licence but gave it the validity of a *new*
DRIVING licence (five years from the card's issue date) and copied the status as it stood. A card
of twelve months that ended in 2025 became an ACTIVE licence valid until about 2029: it passed
``is_valid``, the assignment rule and the case payer. This migration corrects the rows ``0008``
wrote: ``valid_until`` is the card's own ``expiry_date``, and a card whose day has passed is
``EXPIRED``. ``0008`` itself is committed and is not edited (AGENTS.md rule 12).

The backward step does nothing: the wrong dates are not worth restoring, and ``0008``'s own
backward step removes the mapped rows.
"""

from django.db import migrations
from django.utils import timezone

LEGACY_PREFIX = "DRIVER_CARD:"


def forward(apps, schema_editor):
    Licence = apps.get_model("licensing", "Licence")
    DriverLicence = apps.get_model("person", "DriverLicence")

    today = timezone.localdate()
    for licence in Licence.objects.filter(legacy_reference__startswith=LEGACY_PREFIX):
        old_id = licence.legacy_reference[len(LEGACY_PREFIX) :]
        old = DriverLicence.objects.filter(pk=old_id).first()
        if old is None:
            continue
        fields = []
        if licence.valid_until != old.expiry_date:
            licence.valid_until = old.expiry_date
            fields.append("valid_until")
        if licence.status == "ACTIVE" and old.expiry_date and old.expiry_date < today:
            licence.status = "EXPIRED"
            fields.append("status")
        if fields:
            licence.save(update_fields=fields)


class Migration(migrations.Migration):
    dependencies = [
        ("licensing", "0008_x63_map_legacy_driver_licences"),
    ]

    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
