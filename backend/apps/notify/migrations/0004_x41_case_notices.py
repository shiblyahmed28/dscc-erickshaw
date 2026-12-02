"""X4.1: the case notices of an existing server. ``seed_templates`` never changes a rule or a text
that exists, so this adds the new channels to the payer's rules (push everywhere, SMS for a filed
case) and brings the two filed-case texts that were never edited to the new wording. Reversible:
the channels are taken out again (also a PUSH or SMS an administrator had added to those rules
themselves); the texts go back where they still are the new default."""

from django.db import migrations

EVENTS = (
    "enforcement.case_filed",
    "enforcement.case_settled",
    "enforcement.case_reopened",
    "enforcement.case_forwarded",
    "enforcement.case_withdrawn",
)

# channel -> (old body_bn, old body_en, new body_bn, new body_en) of enforcement.case_filed
FILED = {
    "EMAIL": (
        "প্রিয় {{ recipient_name }},\n\n{{ case_no }} নম্বর মামলা দায়ের করা হয়েছে (অপরাধ: {{ offence_code }}, জরিমানা: {{ fine_amount }})।",
        "Dear {{ recipient_name }},\n\nCase {{ case_no }} has been filed (offence: {{ offence_code }}, fine: {{ fine_amount }}).",
        "প্রিয় {{ recipient_name }},\n\n{{ case_no }} নম্বর মামলা দায়ের করা হয়েছে (অপরাধ: {{ offence_name }}, জরিমানা: {{ fine_amount }})। জরিমানা দেবেন: {{ payer_name }}। পরিশোধের শেষ তারিখ: {{ due_date }}।",
        "Dear {{ recipient_name }},\n\nCase {{ case_no }} has been filed (offence: {{ offence_name }}, fine: {{ fine_amount }}). To be paid by: {{ payer_name }}. Last day to pay: {{ due_date }}.",
    ),
    "IN_APP": (
        "{{ case_no }} ({{ offence_code }})",
        "{{ case_no }} ({{ offence_code }})",
        "{{ offence_name }} · {{ fine_amount }} · দেবেন: {{ payer_name }}",
        "{{ offence_name }} · {{ fine_amount }} · payer: {{ payer_name }}",
    ),
}


def _channels(apps, add: bool) -> None:
    EventRule = apps.get_model("notify", "EventRule")
    for rule in EventRule.objects.filter(event_code__in=EVENTS, audience="OWNER"):
        extra = ["PUSH"] + (["SMS"] if rule.event_code == "enforcement.case_filed" else [])
        channels = [c for c in rule.channels if add or c not in extra]
        if add:
            channels += [c for c in extra if c not in channels]
        rule.channels = channels
        rule.save(update_fields=["channels", "updated_at"])


def _texts(apps, forwards: bool) -> None:
    Template = apps.get_model("notify", "Template")
    for channel, (old_bn, old_en, new_bn, new_en) in FILED.items():
        source, target = ((old_bn, old_en), (new_bn, new_en))
        if not forwards:
            source, target = target, source
        Template.objects.filter(
            event_code="enforcement.case_filed",
            channel=channel,
            body_bn=source[0],
            body_en=source[1],
        ).update(body_bn=target[0], body_en=target[1])


def forwards(apps, schema_editor):
    _channels(apps, True)
    _texts(apps, True)


def backwards(apps, schema_editor):
    _channels(apps, False)
    _texts(apps, False)


class Migration(migrations.Migration):
    dependencies = [("notify", "0003_w22_events_devices_push_outbox")]
    operations = [migrations.RunPython(forwards, backwards)]
