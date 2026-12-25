"""Three text messages lost their last value: with real amounts, plates and dates they were longer
than the 60 characters of a text (B-091). A row an administrator edited is left alone."""

from django.db import migrations

TEXTS = {
    "payment.received": (
        "Payment of {{ amount }} received. Receipt {{ receipt_no }}.",
        "Paid {{ amount }}. Receipt {{ receipt_no }}.",
    ),
    "renewal.due": (
        "{{ plate_no }}: renewal {{ amount }} due {{ due_on }}.",
        "Renew {{ plate_no }} by {{ due_on }}.",
    ),
    "registration.life_ending": (
        "{{ plate_no }} registration ends {{ life_end }}.",
        "Reg. {{ plate_no }} ends {{ life_end }}.",
    ),
}


def _swap(apps, old, new):
    Template = apps.get_model("notify", "Template")
    for code, texts in TEXTS.items():
        rows = Template.objects.filter(event_code=code, channel="SMS", is_edited=False)
        rows.filter(body_en=texts[old]).update(body_en=texts[new])
        rows.filter(body_bn=texts[old]).update(body_bn=texts[new])


def forward(apps, schema_editor):
    _swap(apps, 0, 1)


def backward(apps, schema_editor):
    _swap(apps, 1, 0)


class Migration(migrations.Migration):
    dependencies = [("notify", "0010_x11_role_audience_reviewer")]
    operations = [migrations.RunPython(forward, backward)]
