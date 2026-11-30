"""DSCC's decision on a model a manufacturer added (X1.1 S3). A simple approve or reject with
``model.review``; X5.3 replaces it with the MODEL_APPROVAL application. The manufacturer's licence
must still be valid when the model is approved."""

from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError

from . import manufacturers
from .enums import ModelStatus
from .models import ApprovedModel


def pending() -> Any:
    return (
        ApprovedModel.objects.filter(status=ModelStatus.PENDING)
        .select_related("manufacturer")
        .order_by("created_at")
    )


def decide(
    *, actor: Any, model: ApprovedModel, approve: bool, note: str = "", request: Any = None
) -> ApprovedModel:
    note = (note or "").strip()
    if not approve and not note:
        raise BusinessRuleError.from_code("REASON_REQUIRED")
    with transaction.atomic():
        locked = (
            ApprovedModel.objects.select_for_update()
            .select_related("manufacturer")
            .get(pk=model.pk)
        )
        if locked.status != ModelStatus.PENDING:
            raise BusinessRuleError.from_code("MODEL_NOT_PENDING")
        if approve:
            manufacturers.assert_licence_valid(locked.manufacturer)
            if locked.passenger_capacity not in manufacturers.allowed_seats(locked.manufacturer):
                raise BusinessRuleError.from_code(
                    "SEATS_NOT_ALLOWED", seats=locked.passenger_capacity
                )
        before = {"status": locked.status}
        locked.status = ModelStatus.APPROVED if approve else ModelStatus.REJECTED
        if approve:
            locked.approved_on = timezone.localdate()
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.APPROVE if approve else AuditAction.REJECT,
            entity="fleet.approved_model",
            entity_id=locked.pk,
            before=before,
            after={"status": locked.status, "note": note},
            request=request,
        )
    return locked
