"""X10.1 (ADR-X82): the Reviewer (``verification_officer``) was merged into ``officer``. A
notification rule for ``ZONE_ROLE:verification_officer`` now goes to ``ZONE_ROLE:officer``. Where the
event already had an officer rule, its channels take the union and the reviewer rule is switched off
(rules are configuration, kept as rows).

What changed is written into one audit row (the ledger); the reverse undoes exactly that.
"""

from django.db import migrations

OLD, NEW = "ZONE_ROLE:verification_officer", "ZONE_ROLE:officer"
LEDGER_KEY = "x10_1_rules"


def forward(apps, schema_editor):
    EventRule = apps.get_model("notify", "EventRule")
    AuditLog = apps.get_model("core", "AuditLog")
    renamed: list[str] = []
    merged: list[dict[str, object]] = []
    for rule in EventRule.objects.filter(audience=OLD):
        target = EventRule.objects.filter(event_code=rule.event_code, audience=NEW).first()
        if target is None:
            rule.audience = NEW
            rule.save(update_fields=["audience"])
            renamed.append(str(rule.pk))
            continue
        before = list(target.channels)
        if rule.is_active:  # a rule an administrator switched off adds no channel
            target.channels = sorted(set(before) | set(rule.channels))
            target.save(update_fields=["channels"])
        merged.append(
            {
                "old": str(rule.pk),
                "target": str(target.pk),
                "channels_before": before,
                "was_active": rule.is_active,
            }
        )
        rule.is_active = False
        rule.save(update_fields=["is_active"])
    if not renamed and not merged:
        return
    AuditLog.objects.create(
        actor_type="SYSTEM",
        action="CONFIG_CHANGE",
        entity="notify.event_rule",
        entity_id="x10_1_merge",
        before={"audience": OLD},
        after={"audience": NEW, LEDGER_KEY: {"renamed": renamed, "merged": merged}},
    )


def backward(apps, schema_editor):
    EventRule = apps.get_model("notify", "EventRule")
    AuditLog = apps.get_model("core", "AuditLog")
    row = (
        AuditLog.objects.filter(
            entity="notify.event_rule", entity_id="x10_1_merge", after__has_key=LEDGER_KEY
        )
        .order_by("-id")
        .first()
    )
    if row is None:
        return
    ledger = row.after[LEDGER_KEY]
    EventRule.objects.filter(pk__in=ledger["renamed"], audience=NEW).update(audience=OLD)
    for m in ledger["merged"]:
        EventRule.objects.filter(pk=m["target"]).update(channels=m["channels_before"])
        EventRule.objects.filter(pk=m["old"]).update(is_active=m["was_active"])
    AuditLog.objects.create(
        actor_type="SYSTEM",
        action="CONFIG_CHANGE",
        entity="notify.event_rule",
        entity_id="x10_1_merge",
        before={"audience": NEW},
        after={"audience": OLD, "merge_undone": True},
    )


class Migration(migrations.Migration):
    dependencies = [
        ("notify", "0006_template_is_edited"),
        ("core", "0007_audit_log"),
        ("iam", "0023_x101_merge_reviewer_into_officer"),
    ]
    operations = [migrations.RunPython(forward, backward)]
