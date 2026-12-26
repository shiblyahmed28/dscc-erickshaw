# ruff: noqa: E501
"""One message for one fee (B-155). A licence applicant got two texts for the same fee: the general
invoice message, with the date, and the module's own, without it. The module's message stays and
says until when (the garage one in its e-mail). A row an administrator edited is left alone."""

from django.db import migrations

EVENTS = ("driving.fee_due", "driving.licence_fee_due", "garage.fee_due", "garage.licence_fee_due")
OLD_SMS = "Pay the fee {{ fee_amount }} for app {{ application_no }}."
NEW_SMS = "App {{ application_no }}: pay {{ fee_amount }} by {{ due_on }}."
EMAIL = [
    (
        "{{ fee_amount }} টাকা ফি পরিশোধ করতে হবে।",
        "{{ due_on }} তারিখের মধ্যে {{ fee_amount }} টাকা ফি পরিশোধ করতে হবে।",
    ),
    (
        "{{ fee_amount }} টাকা লাইসেন্স ফি পরিশোধ করতে হবে।",
        "{{ due_on }} তারিখের মধ্যে {{ fee_amount }} টাকা লাইসেন্স ফি পরিশোধ করতে হবে।",
    ),
    (
        "needs a fee of {{ fee_amount }}.",
        "needs a fee of {{ fee_amount }} by {{ due_on }}.",
    ),
    (
        "The licence fee of {{ fee_amount }} is due.",
        "The licence fee of {{ fee_amount }} is due by {{ due_on }}.",
    ),
]


def _rows(apps, channel):
    return apps.get_model("notify", "Template").objects.filter(
        event_code__in=EVENTS, channel=channel, is_edited=False
    )


def _swap(apps, forward):
    old, new = (OLD_SMS, NEW_SMS) if forward else (NEW_SMS, OLD_SMS)
    # the garage text has no room for the date: number, kind and amount fill the 60 characters
    sms = _rows(apps, "SMS").filter(event_code__startswith="driving.")
    sms.filter(body_bn=old).update(body_bn=new)
    sms.filter(body_en=old).update(body_en=new)
    for row in _rows(apps, "EMAIL"):
        for old, new in EMAIL:
            before, after = (old, new) if forward else (new, old)
            if after not in row.body_bn or not forward:
                row.body_bn = row.body_bn.replace(before, after)
            if after not in row.body_en or not forward:
                row.body_en = row.body_en.replace(before, after)
        row.save(update_fields=["body_bn", "body_en"])


def forward(apps, schema_editor):
    _swap(apps, True)


def backward(apps, schema_editor):
    _swap(apps, False)


class Migration(migrations.Migration):
    dependencies = [("notify", "0013_appointment_moved_text")]
    operations = [migrations.RunPython(forward, backward)]
