"""W5.1: the lifecycle statuses changed (ADR-W-023). Existing rows are demo data; they are moved
to the closest new status so the dev database stays readable. The reverse maps back (the new
statuses that did not exist before go to their nearest old one)."""

from django.db import migrations

FORWARD = {
    "AWAITING_PAYMENT": "DRAFT",
    "SUBMITTED": "UNDER_DSCC_VERIFICATION",
    "IN_REVIEW": "UNDER_DSCC_VERIFICATION",
    "APPROVED": "REGISTERED",
    "ISSUED": "READY_FOR_COLLECTION",
}
BACKWARD = {
    "FORM_BOUGHT": "SUBMITTED",
    "FITNESS_FEE_DUE": "SUBMITTED",
    "FITNESS_FEE_PAID": "SUBMITTED",
    "INSPECTION_SCHEDULED": "IN_REVIEW",
    "FITNESS_FAILED": "REJECTED",
    "AWAITING_COUNTERSIGN": "IN_REVIEW",
    "FITNESS_COMPLETED": "IN_REVIEW",
    "REGISTRATION_FEE_DUE": "IN_REVIEW",
    "REGISTRATION_FEE_PAID": "IN_REVIEW",
    "UNDER_DSCC_VERIFICATION": "IN_REVIEW",
    "AWAITING_FINAL_APPROVAL": "IN_REVIEW",
    "REGISTERED": "APPROVED",
    "READY_FOR_COLLECTION": "ISSUED",
    "COLLECTED": "ISSUED",
    "CANCELLED": "WITHDRAWN",
}


def _map(apps, table):
    app_model = apps.get_model("workflow", "Application")
    for old, new in table.items():
        app_model.objects.filter(state=old).update(state=new)


def forward(apps, schema_editor):
    _map(apps, FORWARD)


def backward(apps, schema_editor):
    _map(apps, BACKWARD)
    # the history table goes with 0008; nothing else holds a status


class Migration(migrations.Migration):

    dependencies = [("workflow", "0008_w51_stages_status_history_checks")]

    operations = [migrations.RunPython(forward, backward)]
