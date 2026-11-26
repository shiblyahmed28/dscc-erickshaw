"""Backfill the notice flags from the events already sent, so no notice goes out twice."""

from django.db import migrations


def backfill(apps, schema_editor):
    Application = apps.get_model("workflow", "Application")
    EventLog = apps.get_model("core", "EventLog")
    warned: dict[str, int] = {}
    for code, payload in EventLog.objects.filter(
        code__in=[
            "application.in_review",
            "application.decision_warning",
            "application.decision_overdue",
        ]
    ).values_list("code", "payload"):
        app_id = str((payload or {}).get("application_id") or "")
        if not app_id:
            continue
        if code == "application.in_review":
            Application.objects.filter(pk=app_id).update(review_notified=True)
        elif code == "application.decision_overdue":
            Application.objects.filter(pk=app_id).update(decision_overdue_notified=True)
        else:
            days = (payload or {}).get("days_left")
            if isinstance(days, int):
                warned[app_id] = min(days, warned.get(app_id, days))
    for app_id, days in warned.items():
        Application.objects.filter(pk=app_id).update(decision_warned_days=days)


class Migration(migrations.Migration):
    dependencies = [
        ("workflow", "0010_w51_notice_flags"),
        ("core", "0008_event_log"),
    ]

    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]
