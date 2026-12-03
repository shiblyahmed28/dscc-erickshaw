"""X5.1: the manufacturer application now asks for all the papers of REVISION_X §8.1.

``seed_settings`` never touches a setting that exists, so a server seeded before X5.1 would keep
the four documents of X3.2. Where nobody changed that list, a new version (history is kept) takes
effect today. A list an administrator edited is left alone.
"""

from django.db import migrations
from django.utils import timezone

CODE = "LICENCE_DOCS_MANUFACTURER_LICENCE"
REASON = "X5.1: the documents of the manufacturer licence application"
OLD = ["nid_copy", "trade_licence", "company_registration", "tin_certificate"]
NEW = [
    "nid_copy",
    "trade_licence",
    "tin_certificate",
    "bin_certificate",
    "company_registration",
    "premises_deed",
    "fire_safety",
    "environment_clearance",
    "product_brochure",
    "quality_control_plan",
    "battery_takeback",
    "model_photo_front",
    "model_photo_back",
    "model_photo_left",
    "model_photo_right",
]


def forwards(apps, schema_editor):
    Setting = apps.get_model("core", "Setting")
    rows = list(Setting.objects.filter(code=CODE).order_by("effective_from"))
    if len(rows) != 1 or rows[0].value != OLD or rows[0].reason != "initial value":
        return  # not seeded yet (the seed makes the new default), or changed by hand
    today = timezone.localdate()
    if rows[0].effective_from >= today:
        rows[0].value = NEW
        rows[0].save(update_fields=["value", "updated_at"])
        return
    rows[0].effective_to = today  # close the version in effect, then open the new one
    rows[0].save(update_fields=["effective_to", "updated_at"])
    Setting.objects.create(
        code=CODE,
        group=rows[0].group,
        owner_org=rows[0].owner_org,
        value=NEW,
        effective_from=today,
        reason=REASON,
    )


def backwards(apps, schema_editor):
    Setting = apps.get_model("core", "Setting")
    made = Setting.objects.filter(code=CODE, reason=REASON, effective_to__isnull=True).first()
    if made is None or made.value != NEW:
        return  # an administrator's later or same-day version stays
    start = made.effective_from
    made.delete()
    Setting.objects.filter(code=CODE, effective_to=start).update(effective_to=None)


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0016_alter_file_purpose"),
        ("manufacturing", "0001_initial"),
    ]

    operations = [migrations.RunPython(forwards, backwards)]
