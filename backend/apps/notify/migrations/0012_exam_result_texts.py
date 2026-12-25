# ruff: noqa: E501
"""Who passed the driving exam was told "the next attempt may be taken on ." (B-092): the part
about the next attempt is written only when there is one. Edited rows are left alone."""

from django.db import migrations

TEXTS = [
    (
        ' (সুযোগ {{ attempt_no }} নম্বর)। বাকি সুযোগ {{ attempts_left }}। পরবর্তী সুযোগ {{ next_attempt_on }} তারিখে নেওয়া যাবে।',
        ' (সুযোগ {{ attempt_no }} নম্বর)।{% if next_attempt_on %} বাকি সুযোগ {{ attempts_left }}। পরবর্তী সুযোগ {{ next_attempt_on }} তারিখে নেওয়া যাবে।{% endif %}',
    ),
    (
        ' Attempts left: {{ attempts_left }}. The next attempt may be taken on {{ next_attempt_on }}.',
        '{% if next_attempt_on %} Attempts left: {{ attempts_left }}. The next attempt may be taken on {{ next_attempt_on }}.{% endif %}',
    ),
    (
        '{{ application_no }} · বাকি সুযোগ {{ attempts_left }} · পরবর্তী সুযোগ {{ next_attempt_on }}',
        '{{ application_no }}{% if next_attempt_on %} · বাকি সুযোগ {{ attempts_left }} · পরবর্তী সুযোগ {{ next_attempt_on }}{% endif %}',
    ),
    (
        '{{ application_no }} · attempts left: {{ attempts_left }} · next attempt {{ next_attempt_on }}',
        '{{ application_no }}{% if next_attempt_on %} · attempts left: {{ attempts_left }} · next attempt {{ next_attempt_on }}{% endif %}',
    ),
    (
        '{{ application_no }} exam {{ exam_outcome }}, next {{ next_attempt_on }}.',
        '{{ application_no }} exam {{ exam_outcome }}{% if next_attempt_on %}, next {{ next_attempt_on }}{% endif %}.',
    ),
]


def _swap(apps, old, new):
    rows = apps.get_model("notify", "Template").objects.filter(
        event_code="driving.exam_result", is_edited=False
    )
    for row in rows:
        for pair in TEXTS:
            if pair[new] not in row.body_bn:
                row.body_bn = row.body_bn.replace(pair[old], pair[new])
            if pair[new] not in row.body_en:
                row.body_en = row.body_en.replace(pair[old], pair[new])
        row.save(update_fields=["body_bn", "body_en"])


def forward(apps, schema_editor):
    _swap(apps, 0, 1)


def backward(apps, schema_editor):
    _swap(apps, 1, 0)


class Migration(migrations.Migration):
    dependencies = [("notify", "0011_sms_that_fit")]
    operations = [migrations.RunPython(forward, backward)]
