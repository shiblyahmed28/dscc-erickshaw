"""X9.1 H.4 (4): the chassis limits and the refund switches move to their own groups.

The X3 audit found settings under a module tab that had nothing to do with them: the chassis
limits (read by ``manufacturing`` and ``fleet``) and the refund switches (read by
``finance/refunds.py``) sat in the registration group, so they showed under the Registration tab.

They now sit in groups of their own — ``chassis`` (the Manufacturer module) and ``refund`` (the
Finance module) — which also gives each of them the permission that matches its module.

Only the **group** moves, exactly as in ``0017_x62_exam_pass_percent_group.py``: a group is a UI
grouping, and the code reads every one of these settings by its key. The value, the reason and
everything an administrator saved are untouched."""

from django.db import migrations

MOVES = (
    ("CHASSIS_MAX_SPEED_LIMITER_KMH", "chassis"),
    ("CHASSIS_MAX_HORN_DB", "chassis"),
    ("CHASSIS_FAILED_ATTEMPTS_FREEZE", "chassis"),
    ("CHASSIS_FAILED_WINDOW_HOURS", "chassis"),
    ("CHASSIS_SALE_CODE_LENGTH", "chassis"),
    ("REFUND_ENABLED_TREASURY", "refund"),
    ("REFUND_REQUIRES_TWO_PEOPLE", "refund"),
)
BACK = ("registration",)


def forward(apps, schema_editor):
    setting = apps.get_model("core", "Setting")
    for code, group in MOVES:
        setting.objects.filter(code=code).update(group=group)


def backward(apps, schema_editor):
    setting = apps.get_model("core", "Setting")
    for code, _group in MOVES:
        setting.objects.filter(code=code).update(group=BACK[0])


class Migration(migrations.Migration):

    dependencies = [("core", "0017_x62_exam_pass_percent_group")]

    operations = [migrations.RunPython(forward, backward)]
