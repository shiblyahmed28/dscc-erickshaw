"""X10.1 (ADR-X82): the Reviewer (``verification_officer``) was merged into ``officer``
(``iam/0023``). Every policy step, application step and approval task that named the reviewer now
names the officer, so the verification work of open applications reaches the merged role.

The ids that moved are written into one audit row (the ledger); the reverse moves exactly those back.
"""

from django.db import migrations

OLD, NEW = "verification_officer", "officer"
LEDGER_KEY = "x10_1_steps"
# The steps move (policy and application steps are the shared definition the inbox and the
# dashboard read); a task moves only while it is open: a finished task keeps its history.
TARGETS = (
    ("ApprovalStep", "role", {}),
    ("ApplicationStep", "role", {}),
    ("ApprovalTask", "assignee_role", {"status": "PENDING"}),
)


def forward(apps, schema_editor):
    Role = apps.get_model("iam", "Role")
    AuditLog = apps.get_model("core", "AuditLog")
    old = Role.objects.filter(code=OLD).first()
    new = Role.objects.filter(code=NEW).first()
    if old is None or new is None:
        return
    moved: dict[str, list[str]] = {}
    for model, field, only in TARGETS:
        qs = apps.get_model("workflow", model).objects.filter(**{field: old}, **only)
        ids = [str(pk) for pk in qs.values_list("pk", flat=True)]
        qs.update(**{field: new})
        moved[model] = ids
    if not any(moved.values()):
        return
    AuditLog.objects.create(
        actor_type="SYSTEM",
        action="CONFIG_CHANGE",
        entity="workflow.role_merge",
        entity_id=str(old.pk),
        before={"role": OLD},
        after={"role": NEW, LEDGER_KEY: moved},
    )


def backward(apps, schema_editor):
    Role = apps.get_model("iam", "Role")
    AuditLog = apps.get_model("core", "AuditLog")
    old = Role.objects.filter(code=OLD).first()
    new = Role.objects.filter(code=NEW).first()
    if old is None or new is None:
        return
    row = (
        AuditLog.objects.filter(
            entity="workflow.role_merge", entity_id=str(old.pk), after__has_key=LEDGER_KEY
        )
        .order_by("-id")
        .first()
    )
    if row is None:
        return
    moved = row.after[LEDGER_KEY]
    for model, field, _only in TARGETS:
        apps.get_model("workflow", model).objects.filter(
            pk__in=moved.get(model, []), **{field: new}
        ).update(**{field: old})
    AuditLog.objects.create(
        actor_type="SYSTEM",
        action="CONFIG_CHANGE",
        entity="workflow.role_merge",
        entity_id=str(old.pk),
        before={"role": NEW},
        after={"role": OLD, "merge_undone": True},
    )


class Migration(migrations.Migration):
    dependencies = [
        ("workflow", "0019_x34_committees"),
        ("iam", "0023_x101_merge_reviewer_into_officer"),
    ]
    operations = [migrations.RunPython(forward, backward)]
