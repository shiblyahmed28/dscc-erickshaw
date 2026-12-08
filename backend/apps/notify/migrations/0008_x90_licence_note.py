"""ADR-X90: the stored messages and the settings drop the outside-agency wording. A server keeps
its templates in the database, so changing the defaults alone would not reach it.

The reverse does nothing: the old sentence is not wanted back."""

from django.db import migrations

PHRASES = (
    " এটি বিআরটিএ ড্রাইভিং লাইসেন্স নয়।",
    " This is not a BRTA driving licence.",
    " · এটি বিআরটিএ ড্রাইভিং লাইসেন্স নয়",
    " · not a BRTA driving licence",
)
FIELDS = ("subject_bn", "subject_en", "body_bn", "body_en")


def forward(apps, schema_editor):
    Template = apps.get_model("notify", "Template")
    for row in Template.objects.filter(event_code="driving.licence_issued"):
        for field in FIELDS:
            text = getattr(row, field)
            for phrase in PHRASES:
                text = text.replace(phrase, "")
            text = text.replace("(not a BRTA licence)", "issued")
            setattr(row, field, text)
        row.save(update_fields=list(FIELDS))
    Setting = apps.get_model("core", "Setting")
    for setting in Setting.objects.filter(code="DRIVER_LICENCE_REQUIRED_ITEMS"):
        if isinstance(setting.value, list) and "brta_licence" in setting.value:
            setting.value = [item for item in setting.value if item != "brta_licence"]
            setting.save(update_fields=["value"])


class Migration(migrations.Migration):
    dependencies = [
        ("notify", "0007_x101_reviewer_audience_to_officer"),
        ("core", "0018_x91_settings_module_tabs"),
    ]

    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
