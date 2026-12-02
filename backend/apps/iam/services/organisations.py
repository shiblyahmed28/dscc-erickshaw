"""Organisations (W1.1, ADR-W-001): only the super admin creates or edits them. Every change is
audited. A manufacturer's organisation is created with the manufacturer (W4.1)."""

import re
import uuid
from typing import Any

from django.db import transaction

from apps.core import audit
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError

from ..enums import OrganisationKind
from ..models import Organisation, User
from . import _common as c

CODE_RE = re.compile(r"^[A-Z][A-Z0-9_-]{1,39}$")
AUDIT_FIELDS = (
    "code",
    "kind",
    "name_bn",
    "name_en",
    "header_text_bn",
    "header_text_en",
    "logo_file_id",
    "parent_id",
    "is_active",
)
# the kinds with exactly one organisation each (created by the seeds); more can only be added for
# manufacturers
SINGLE = (
    OrganisationKind.DSCC,
    OrganisationKind.POLICE,
    OrganisationKind.TREASURY,
    OrganisationKind.COMMITTEE,
    OrganisationKind.CITIZEN,
)


def _only_super_admin(actor: User) -> None:
    if not c.is_system_owner(actor):
        raise c.org_forbidden()


def create_organisation(*, actor: User, data: dict[str, Any]) -> Organisation:
    _only_super_admin(actor)
    code = str(data["code"]).strip().upper()
    if not CODE_RE.match(code):
        raise BusinessRuleError(
            "ORG_CODE_INVALID",
            "কোডে বড় ইংরেজি অক্ষর, সংখ্যা, - ও _ থাকবে (সর্বোচ্চ চল্লিশ অক্ষর)।",
            "The code may contain capital letters, digits, - and _ (2 to 40 characters).",
        )
    if data["kind"] in SINGLE:
        raise ConflictError(
            "ORG_KIND_FIXED",
            "এই ধরনের প্রতিষ্ঠান একটিই থাকে।",
            "There is only one organisation of this kind.",
        )
    if Organisation.objects.filter(code=code).exists():
        raise ConflictError(
            "ORG_CODE_EXISTS", "এই কোডের প্রতিষ্ঠান আছে।", "An organisation with this code exists."
        )
    with transaction.atomic():
        org = Organisation(
            code=code,
            kind=data["kind"],
            name_bn=data["name_bn"],
            name_en=data["name_en"],
            header_text_bn=data.get("header_text_bn", ""),
            header_text_en=data.get("header_text_en", ""),
            parent_id=data.get("parent"),
        )
        org.stamp(actor)
        org.save()
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="iam.organisation",
            entity_id=org.pk,
            after=audit.snapshot(org, AUDIT_FIELDS),
        )
    return org


def create_manufacturer_organisation(
    *, actor: User | None, code: str, name_bn: str, name_en: str
) -> Organisation:
    """The organisation made together with a manufacturer (W4.1). Whoever may create the
    manufacturer may call this; the code is derived from the manufacturer's and made unique."""
    base = "MFR-" + re.sub(r"[^A-Z0-9]+", "-", code.upper()).strip("-")[:30]
    if not CODE_RE.match(base):
        base = "MFR-" + uuid.uuid4().hex[:8].upper()
    candidate, n = base, 1
    while Organisation.objects.filter(code=candidate).exists():
        n += 1
        candidate = f"{base[:36]}-{n}"
    with transaction.atomic():
        org = Organisation(
            code=candidate, kind=OrganisationKind.MANUFACTURER, name_bn=name_bn, name_en=name_en
        )
        org.stamp(actor)
        org.save()
        audit.record(
            actor=actor,
            action=AuditAction.CREATE,
            entity="iam.organisation",
            entity_id=org.pk,
            after=audit.snapshot(org, AUDIT_FIELDS),
        )
    return org


def update_organisation(
    *, actor: User, organisation: Organisation, changes: dict[str, Any]
) -> Organisation:
    _only_super_admin(actor)
    allowed = {"name_bn", "name_en", "header_text_bn", "header_text_en", "logo_file", "is_active"}
    if set(changes) - allowed:
        raise BusinessRuleError("VALIDATION", "অনুমোদিত নয় এমন ক্ষেত্র।", "Fields not allowed.")
    with transaction.atomic():
        org = Organisation.objects.select_for_update().get(pk=organisation.pk)
        if changes.get("is_active") is False and org.kind in SINGLE:
            raise ConflictError(
                "ORG_KIND_FIXED",
                "এই প্রতিষ্ঠান নিষ্ক্রিয় করা যায় না।",
                "This organisation cannot be deactivated.",
            )
        before = audit.snapshot(org, AUDIT_FIELDS)
        for field, value in changes.items():
            setattr(org, "logo_file_id" if field == "logo_file" else field, value)
        org.stamp(actor)
        org.save()
        audit.record(
            actor=actor,
            action=AuditAction.UPDATE,
            entity="iam.organisation",
            entity_id=org.pk,
            before=before,
            after=audit.snapshot(org, AUDIT_FIELDS),
        )
    return org
