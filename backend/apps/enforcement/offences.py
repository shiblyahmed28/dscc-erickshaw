"""Offence types and their fines: a Police master (X1.3, Gazette Rule 19).

* Each offence has effective-dated fine versions (``EnfOffenceFine``) changed the same way as fees
  (``core.versioning``, ADR-017): a change closes the version in effect and starts a new one; a
  version already in effect is never edited, so a case keeps the amount it was filed with.
* ``fine_for`` picks the version in effect on the filing date and decides whether the repeat
  amount applies: the same offence code against the same subject again within
  ``ENF_REPEAT_WINDOW_DAYS`` (a withdrawn case does not count).
* Only holders of ``settings.police.enforcement`` (the police administrator; the super admin holds
  everything) create offences or change fines. Every write is audited.
"""

import re
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.core import audit, settings_store, versioning
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.messages import message_pair
from apps.core.rule_services import check_back_dating, require_text
from apps.finance.services import parse_amount
from apps.iam import selectors as iam_selectors

from .enums import CaseStatus, PayerRole, SubjectType
from .models import EnfCase, EnfOffenceFine, EnfOffenceType

MANAGE = "settings.police.enforcement"
REPEAT_WINDOW = "ENF_REPEAT_WINDOW_DAYS"
DUPLICATE_WINDOW = "ENF_DUPLICATE_WINDOW_MINUTES"
RULE_REF = "Rule 19, S.R.O. 384-Law/2026"
FINE_FIELDS = (
    "code",
    "fine_amount",
    "repeat_amount",
    "vat_applicable",
    "effective_from",
    "effective_to",
)
OFFENCE_FIELDS = (
    "offence_code",
    "title_bn",
    "title_en",
    "description_bn",
    "description_en",
    "rule_ref",
    "is_active",
)


@dataclass(frozen=True)
class FineQuote:
    """What a case filed now would be fined, and why."""

    version: EnfOffenceFine
    amount: Decimal
    is_repeat: bool


def version_on(offence: EnfOffenceType, on: date | None = None) -> EnfOffenceFine | None:
    day = on or timezone.localdate()
    return (
        EnfOffenceFine.objects.filter(offence_type=offence, effective_from__lte=day)
        .filter(Q(effective_to__isnull=True) | Q(effective_to__gt=day))
        .order_by("-effective_from")
        .first()
    )


def upcoming(offence: EnfOffenceType, on: date | None = None) -> EnfOffenceFine | None:
    day = on or timezone.localdate()
    return (
        EnfOffenceFine.objects.filter(offence_type=offence, effective_from__gt=day)
        .order_by("effective_from")
        .first()
    )


# a driver is one person whether filed from their profile or their driving licence (X4.1)
DRIVER_SUBJECTS = (SubjectType.DRIVER, SubjectType.DRIVING_LICENCE)


def is_repeat(
    *,
    offence: EnfOffenceType,
    subject_type: str,
    subject_id: Any,
    at: Any,
    person_id: Any = None,
    payer_role: str = "",
) -> bool:
    """Was the same offence filed within the repeat window before ``at``? When a driver pays
    (``person_id``), that driver's own history counts, from any vehicle, profile or licence, and
    another driver's never does. Otherwise the history of the subject (the vehicle, or the owner).
    Withdrawn cases do not count."""
    days = int(settings_store.get_value(REPEAT_WINDOW))
    return (
        EnfCase.objects.filter(
            _same_offender(subject_type, subject_id, person_id, payer_role),
            offence_type=offence,
            filed_at__gte=at - timedelta(days=days),
            filed_at__lte=at,
        )
        .exclude(status=CaseStatus.WITHDRAWN)
        .exists()
    )


def same_incident(
    *,
    offence: EnfOffenceType,
    subject_type: str,
    subject_id: Any,
    occurred_at: Any,
    person_id: Any = None,
    payer_role: str = "",
) -> list[str]:
    """The numbers of cases for the same offence and offender at about the same time
    (``ENF_DUPLICATE_WINDOW_MINUTES``, 0 = never): probably the same incident filed twice."""
    minutes = int(settings_store.get_value(DUPLICATE_WINDOW))
    if not minutes:
        return []
    window = timedelta(minutes=minutes)
    return list(
        EnfCase.objects.filter(
            _same_offender(subject_type, subject_id, person_id, payer_role),
            offence_type=offence,
            occurred_at__range=(occurred_at - window, occurred_at + window),
        )
        .exclude(status=CaseStatus.WITHDRAWN)
        .order_by("filed_at")
        .values_list("case_no", flat=True)
    )


def _same_offender(subject_type: str, subject_id: Any, person_id: Any, payer_role: str) -> Q:
    if person_id is not None and (
        payer_role == PayerRole.DRIVER or subject_type in DRIVER_SUBJECTS
    ):
        return Q(payer_role=PayerRole.DRIVER, owner_person_id=person_id) | Q(
            subject_type__in=DRIVER_SUBJECTS, owner_person_id=person_id
        )
    return Q(subject_type=subject_type, subject_id=subject_id)


def fine_for(
    *,
    offence: EnfOffenceType,
    subject_type: str,
    subject_id: Any,
    at: Any = None,
    person_id: Any = None,
    payer_role: str = "",
) -> FineQuote:
    """The fine of a case filed at ``at`` (default now). No version in effect: refused."""
    when = at or timezone.now()
    version = version_on(offence, timezone.localtime(when).date())
    if version is None:
        raise BusinessRuleError.from_code("OFFENCE_FINE_NOT_SET", code=offence.offence_code)
    repeat = is_repeat(
        offence=offence,
        subject_type=subject_type,
        subject_id=subject_id,
        at=when,
        person_id=person_id,
        payer_role=payer_role,
    )
    amount = Decimal(version.repeat_amount if repeat else version.fine_amount)
    return FineQuote(version=version, amount=amount, is_repeat=repeat)


# ---------------------------------------------------------------------------- writes


def _snap_fine(row: EnfOffenceFine) -> dict[str, Any]:
    return audit.snapshot(row, FINE_FIELDS)


def _snap_offence(row: EnfOffenceType) -> dict[str, Any]:
    return audit.snapshot(row, OFFENCE_FIELDS)


def _require_manage(actor: Any) -> None:
    """Only administrators change master settings (hard rule 21): checked here, not only in the
    view."""
    if not (
        iam_selectors.is_super_admin(actor) or iam_selectors.effective_access(actor).has(MANAGE)
    ):
        bn, en = message_pair("PERMISSION_REQUIRED")
        raise BusinessRuleError("PERMISSION_REQUIRED", bn, en, status=403)


def _code(value: str) -> str:
    code = (value or "").strip().upper()
    if not re.fullmatch(r"[A-Z0-9_-]{1,20}", code):  # ASCII only (no Bangla digits in codes)
        raise BusinessRuleError.from_code("OFFENCE_CODE_INVALID")
    return code


def create_offence(
    *,
    actor: Any,
    offence_code: str,
    title_bn: str,
    title_en: str,
    fine_amount: Any,
    repeat_amount: Any = None,
    vat_applicable: bool = False,
    effective_from: date | None = None,
    rule_ref: str = RULE_REF,
    description_bn: str = "",
    description_en: str = "",
    request: Any = None,
) -> EnfOffenceType:
    """A new offence with its first fine version (from today unless a date is given)."""
    _require_manage(actor)
    code = _code(offence_code)
    title_bn = require_text(title_bn, "TITLE_REQUIRED")
    title_en = require_text(title_en, "TITLE_REQUIRED")
    fine = parse_amount(fine_amount)
    repeat = fine if repeat_amount in (None, "") else parse_amount(repeat_amount)
    start = effective_from or timezone.localdate()
    if start < timezone.localdate():
        back = versioning.Plan(
            kind="change", effective_from=start, effective_to=None, back_dated=True
        )
        check_back_dating(actor, back)
    with transaction.atomic():
        if EnfOffenceType.objects.select_for_update().filter(offence_code=code).exists():
            raise BusinessRuleError.from_code("OFFENCE_CODE_TAKEN", code=code)
        offence = EnfOffenceType(
            offence_code=code,
            title_bn=title_bn,
            title_en=title_en,
            description_bn=description_bn.strip()[:300],
            description_en=description_en.strip()[:300],
            rule_ref=(rule_ref or "").strip()[:120],
            is_active=True,
        )
        offence.stamp(actor)
        offence.save()
        version = EnfOffenceFine(
            code=code,
            offence_type=offence,
            fine_amount=fine,
            repeat_amount=repeat,
            vat_applicable=bool(vat_applicable),
            effective_from=start,
        )
        version.stamp(actor)
        version.save()
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="enforcement.offence_type",
            entity_id=offence.pk,
            after={**_snap_offence(offence), "fine": _snap_fine(version)},
            request=request,
        )
    return offence


def update_offence(
    *,
    actor: Any,
    offence: EnfOffenceType,
    values: dict[str, Any],
    request: Any = None,
) -> EnfOffenceType:
    """Names, description, rule reference and the active switch (never the code or money)."""
    _require_manage(actor)
    allowed = {"title_bn", "title_en", "description_bn", "description_en", "rule_ref", "is_active"}
    with transaction.atomic():
        row = EnfOffenceType.objects.select_for_update().get(pk=offence.pk)
        before = _snap_offence(row)
        for key, value in values.items():
            if key not in allowed:
                continue
            if key in ("title_bn", "title_en"):
                value = require_text(value, "TITLE_REQUIRED")
            elif key != "is_active":
                value = (value or "").strip()
            setattr(row, key, value)
        row.stamp(actor)
        row.save()
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="enforcement.offence_type",
            entity_id=row.pk,
            before=before,
            after=_snap_offence(row),
            request=request,
        )
    return row


@dataclass(frozen=True)
class Outcome:
    plan: versioning.Plan
    version: EnfOffenceFine | None


def change_fine(
    *,
    actor: Any,
    offence: EnfOffenceType,
    fine_amount: Any,
    effective_from: date,
    reason: str,
    repeat_amount: Any = None,
    vat_applicable: bool | None = None,
    dry_run: bool = False,
    request: Any = None,
) -> Outcome:
    """A new fine version from ``effective_from``; the one in effect then is closed. Cases already
    filed keep their own amount (their invoice is never rewritten)."""
    _require_manage(actor)
    fine = parse_amount(fine_amount)
    reason = require_text(reason, "REASON_REQUIRED")
    today = timezone.localdate()
    code = offence.offence_code
    if dry_run:
        rows = list(EnfOffenceFine.objects.filter(code=code).order_by("effective_from"))
        plan = versioning.plan_change(rows, effective_from, today)
        check_back_dating(actor, plan)
        return Outcome(plan, None)
    with transaction.atomic():
        rows = versioning.lock_versions(EnfOffenceFine, code)
        plan = versioning.plan_change(rows, effective_from, today)
        check_back_dating(actor, plan)
        current = versioning.containing(rows, effective_from)
        assert current is not None  # noqa: S101 (plan_change refused otherwise)
        before = _snap_fine(current)
        new = versioning.apply_change(
            EnfOffenceFine,
            rows,
            plan,
            code=code,
            values={
                "offence_type": offence,
                "fine_amount": fine,
                "repeat_amount": fine
                if repeat_amount in (None, "")
                else parse_amount(repeat_amount),
                "vat_applicable": current.vat_applicable
                if vat_applicable is None
                else bool(vat_applicable),
            },
            actor=actor,
        )
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="enforcement.offence_fine",
            entity_id=new.pk,
            before=before,
            after={**_snap_fine(new), "reason": reason, "plan": plan.as_dict()},
            request=request,
        )
    return Outcome(plan, new)


def delete_future_fine(
    *, actor: Any, version: EnfOffenceFine, reason: str, request: Any = None
) -> Outcome:
    """Take back a fine version that has not started yet; the previous one runs on."""
    _require_manage(actor)
    reason = require_text(reason, "REASON_REQUIRED")
    today = timezone.localdate()
    with transaction.atomic():
        rows = versioning.lock_versions(EnfOffenceFine, version.code)
        target = next(r for r in rows if r.pk == version.pk)
        if len(rows) == 1:  # an offence always keeps one fine
            raise BusinessRuleError.from_code("VERSION_LAST")
        plan = versioning.plan_delete(rows, target, today)
        before = _snap_fine(target)
        versioning.apply_delete(rows, target, plan, actor=actor)
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="enforcement.offence_fine",
            entity_id=version.pk,
            before=before,
            after={"deleted": True, "reason": reason, "plan": plan.as_dict()},
            request=request,
        )
    return Outcome(plan, None)
