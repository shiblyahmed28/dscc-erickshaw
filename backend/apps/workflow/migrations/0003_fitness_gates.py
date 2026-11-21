"""Add the fitness gates to the default NEW/REGULARISE policies (P3.3).

``INSPECTION_PASSED`` goes on the Inspector step and ``FITNESS_COUNTERSIGNED`` on the Traffic step,
for the existing default (all-zones) policies, so a database seeded before P3.3 behaves like a
fresh one. Reversible: the gate names are removed again.
"""

from django.db import migrations

TARGETS = {"inspector": "INSPECTION_PASSED", "traffic_countersigner": "FITNESS_COUNTERSIGNED"}


def add_gates(apps, schema_editor):
    Step = apps.get_model("workflow", "ApprovalStep")
    steps = Step.objects.filter(
        policy__application_type__in=["NEW", "REGULARISE"],
        policy__op_zone__isnull=True,
        role__code__in=list(TARGETS),
    ).select_related("role")
    for step in steps:
        gate = TARGETS[step.role.code]
        if gate not in step.gates:
            step.gates = [*step.gates, gate]
            step.save(update_fields=["gates"])


def remove_gates(apps, schema_editor):
    Step = apps.get_model("workflow", "ApprovalStep")
    for step in Step.objects.filter(gates__overlap=list(TARGETS.values())):
        step.gates = [g for g in step.gates if g not in TARGETS.values()]
        step.save(update_fields=["gates"])


class Migration(migrations.Migration):
    dependencies = [
        ("workflow", "0002_approval_engine"),
        ("compliance", "0001_fitness_models"),
    ]
    operations = [migrations.RunPython(add_gates, remove_gates)]
