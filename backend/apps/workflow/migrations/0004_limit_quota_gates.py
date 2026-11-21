"""Add the per-NID limit and zone quota gates to the final step of the default NEW/REGULARISE
policies (P3.5), so a database seeded before P3.5 behaves like a fresh one. Reversible."""

from django.db import migrations

NEW_GATES = ["NID_LIMIT_OK", "QUOTA_AVAILABLE"]


def add_gates(apps, schema_editor):
    Step = apps.get_model("workflow", "ApprovalStep")
    steps = Step.objects.filter(
        policy__application_type__in=["NEW", "REGULARISE"],
        policy__op_zone__isnull=True,
        role__code="approver",
    )
    for step in steps:
        add = [g for g in NEW_GATES if g not in step.gates]
        if add:
            step.gates = [*step.gates, *add]
            step.save(update_fields=["gates"])


def remove_gates(apps, schema_editor):
    Step = apps.get_model("workflow", "ApprovalStep")
    for step in Step.objects.filter(gates__overlap=NEW_GATES):
        step.gates = [g for g in step.gates if g not in NEW_GATES]
        step.save(update_fields=["gates"])


class Migration(migrations.Migration):
    dependencies = [("workflow", "0003_fitness_gates")]
    operations = [migrations.RunPython(add_gates, remove_gates)]
