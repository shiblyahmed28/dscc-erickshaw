"""Fitness orchestration for the approval chain (P3.3).

Compliance cannot import workflow, so the step that countersigns a certificate **and** approves the
Traffic task in one transaction lives here.
"""

from typing import Any

from django.db import transaction

from apps.compliance import selectors as compliance
from apps.compliance import serializers as compliance_serializers
from apps.compliance import services as compliance_services
from apps.core.exceptions import BusinessRuleError
from apps.core.permissions import user_has_permission
from apps.iam.models import User

from . import approvals
from .models import Application, ApprovalTask


def countersign_and_approve(
    *, actor: User, task: ApprovalTask, comment: str = "", request: Any = None
) -> ApprovalTask:
    """Countersign the application's pending certificate, then approve this task. If the approval
    is refused (not eligible, claimed, another gate fails) nothing is countersigned."""
    app = task.application
    with transaction.atomic():
        cert = compliance.pending_application_certificate(app.vehicle_id, app.pk)
        if cert is None:
            raise BusinessRuleError.from_code("FITNESS_NOT_PENDING")
        compliance_services.countersign_certificate(actor=actor, certificate=cert)
        return approvals.approve(actor=actor, task=task, comment=comment, request=request)


def summary(app: Application, user: Any) -> dict[str, Any] | None:
    """What the review screen shows about fitness: the latest inspection and certificate linked to
    this application, and whether this user may start an inspection or countersign now."""
    if app.vehicle_id is None:
        return None
    insp = compliance.latest_application_inspection(app.vehicle_id, app.pk)
    cert = (
        compliance.pending_application_certificate(app.vehicle_id, app.pk)
        or compliance.application_certificate(app.vehicle_id, app.pk)
        or (getattr(insp, "certificate", None) if insp else None)
    )
    return {
        "vehicle_id": str(app.vehicle_id),
        "inspection": (
            {
                "id": str(insp.pk),
                "inspection_no": insp.inspection_no,
                "kind": insp.kind,
                "result": insp.result,
                "open": insp.completed_at is None,
                "needs_reinspection": insp.needs_reinspection,
                "has_defect_notice": insp.defect_file_id is not None,
                "defects_summary": insp.defects_summary,
                "reinspection_block": compliance_serializers.reinspection_block(insp),
            }
            if insp
            else None
        ),
        "certificate": compliance_serializers.CertificateSerializer(cert).data if cert else None,
        "can_record": user_has_permission(user, "inspection.record"),
        "can_countersign": user_has_permission(user, "fitness.countersign"),
    }
