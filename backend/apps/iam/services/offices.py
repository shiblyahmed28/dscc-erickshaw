"""Offices master (docs/DATABASE.md §4). Zone links are added in P1.3."""

import re
from typing import Any

from django.db import transaction

from apps.core import audit
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError

from ..models import Office, User

OFFICE_FIELDS = (
    "code",
    "name_bn",
    "name_en",
    "office_type",
    "address_bn",
    "address_en",
    "phone",
    "is_active",
)
CODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,29}$")


def create_office(*, actor: User, data: dict[str, Any]) -> Office:
    code = str(data.get("code", ""))
    if not CODE_RE.match(code):
        raise BusinessRuleError(
            "OFFICE_CODE_INVALID",
            "অফিস কোডে শুধু বড় ইংরেজি অক্ষর, সংখ্যা, ড্যাশ ও আন্ডারস্কোর থাকবে।",
            "The office code may only contain upper-case letters, digits, dashes and underscores.",
        )
    if Office.objects.filter(code=code).exists():
        raise ConflictError(
            "OFFICE_CODE_EXISTS",
            "এই কোডের একটি অফিস আছে।",
            "An office with this code already exists.",
        )
    with transaction.atomic():
        office = Office(**{k: v for k, v in data.items() if k in OFFICE_FIELDS})
        office.stamp(actor)
        office.save()
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="iam.office",
            entity_id=office.pk,
            after=audit.snapshot(office, OFFICE_FIELDS),
        )
    return office


def update_office(*, actor: User, office: Office, changes: dict[str, Any]) -> Office:
    changes = {k: v for k, v in changes.items() if k in OFFICE_FIELDS and k != "code"}
    with transaction.atomic():
        office = Office.objects.select_for_update().get(pk=office.pk)
        before = audit.snapshot(office, OFFICE_FIELDS)
        for field, value in changes.items():
            setattr(office, field, value)
        office.stamp(actor)
        office.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="iam.office",
            entity_id=office.pk,
            before=before,
            after=audit.snapshot(office, OFFICE_FIELDS),
        )
    return office
