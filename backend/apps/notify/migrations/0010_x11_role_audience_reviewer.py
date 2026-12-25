"""The Reviewer (``verification_officer``) was merged into ``officer`` (ADR-X82). Migration 0007 moved
the ``ZONE_ROLE:`` rules; a rule an administrator wrote for ``ROLE:verification_officer`` still
reached nobody. It now goes to ``ROLE:officer``; where that rule exists already, the old one is
switched off. Not undone on reverse: the old audience has no holders."""

from django.db import migrations

OLD, NEW = "ROLE:verification_officer", "ROLE:officer"


def forward(apps, schema_editor):
    EventRule = apps.get_model("notify", "EventRule")
    AuditLog = apps.get_model("core", "AuditLog")
    moved = 0
    for rule in EventRule.objects.filter(audience=OLD, is_active=True):
        target = EventRule.objects.filter(event_code=rule.event_code, audience=NEW).first()
        if target is None:
            rule.audience = NEW
            rule.save(update_fields=["audience"])
        else:
            if target.is_active:
                target.channels = sorted(set(target.channels) | set(rule.channels))
                target.save(update_fields=["channels"])
            rule.is_active = False
            rule.save(update_fields=["is_active"])
        moved += 1
    if moved:
        AuditLog.objects.create(
            actor_type="SYSTEM",
            action="CONFIG_CHANGE",
            entity="notify.event_rule",
            entity_id="x11_role_audience",
            before={"audience": OLD},
            after={"audience": NEW, "rules": moved},
        )


class Migration(migrations.Migration):
    dependencies = [("notify", "0009_x11_approved_sms")]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
