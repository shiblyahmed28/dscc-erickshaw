"""Writes of the manufacturer module's masters (X5.1)."""

from typing import Any

from django.db import IntegrityError, transaction

from apps.core import audit
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError, ConflictError

from .models import Speedometer

ENTITY = "manufacturing.speedometer"
FIELDS = (
    "maker",
    "model_name",
    "buet_approval_no",
    "buet_approved_on",
    "valid_until",
    "certificate",
    "is_active",
)


def _apply(row: Speedometer, values: dict[str, Any]) -> None:
    unknown = set(values) - set(FIELDS)
    if unknown:
        raise TypeError(f"unknown speedometer fields: {sorted(unknown)}")
    for key, value in values.items():
        setattr(row, key, value.strip() if isinstance(value, str) else value)


def _check(row: Speedometer, *, new_certificate: bool) -> None:
    if row.valid_until < row.buet_approved_on:
        raise BusinessRuleError.from_code("SPEEDOMETER_DATES_INVALID")
    if new_certificate and row.certificate.purpose != FilePurpose.SPEEDOMETER_CERT:
        raise BusinessRuleError.from_code("FILE_NOT_FOUND")
    other = Speedometer.objects.filter(buet_approval_no__iexact=row.buet_approval_no)
    if other.exclude(pk=row.pk).exists():
        raise ConflictError.from_code("SPEEDOMETER_APPROVAL_TAKEN")


def _save(row: Speedometer) -> None:
    try:
        with transaction.atomic():
            row.save()
    except IntegrityError as exc:  # two administrators typed the same number at once
        raise ConflictError.from_code("SPEEDOMETER_APPROVAL_TAKEN") from exc


@transaction.atomic
def create_speedometer(*, actor: Any, values: dict[str, Any], request: Any = None) -> Speedometer:
    row = Speedometer()
    _apply(row, values)
    _check(row, new_certificate=True)
    row.stamp(actor)
    _save(row)
    audit.record(
        actor=actor,
        action=AuditAction.CREATE,
        entity=ENTITY,
        entity_id=row.pk,
        after=audit.snapshot(row, FIELDS),
        request=request,
    )
    return row


@transaction.atomic
def update_speedometer(
    *, actor: Any, speedometer: Speedometer, values: dict[str, Any], request: Any = None
) -> Speedometer:
    """Change a row or switch it off. Applications already made keep their own copy of the maker,
    model and approval number; a submit checks the row again."""
    row = Speedometer.objects.select_for_update().get(pk=speedometer.pk)
    before = audit.snapshot(row, FIELDS)
    old_file = row.certificate_id
    _apply(row, values)
    _check(row, new_certificate=row.certificate_id != old_file)
    row.stamp(actor)
    _save(row)
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity=ENTITY,
        entity_id=row.pk,
        before=before,
        after=audit.snapshot(row, FIELDS),
        request=request,
    )
    return row
