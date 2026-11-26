"""Automatic checks of an application (W5.1), run at submit and stored in
``workflow_check_result`` (the latest run per code).

Each check is a function registered under a code that looks at the submitted application (its
owner, vehicle and documents exist by then) and answers PASS, WARN, FAIL or SKIPPED with a small
``detail`` that never holds an identity number. They inform the officers and the
STRAIGHT_THROUGH_TO_CRO auto-skip; they never block on their own (the submit already refuses what
the rules forbid, e.g. an owner under the minimum age). The officers' own verification ticks
(documents, NID) are separate. Later sub-phases add checks with ``@check("CODE")``.
"""

from collections.abc import Callable
from datetime import date
from typing import Any

from django.utils import timezone

from apps.core import audit, rules
from apps.core.enums import AuditAction

from .enums import CheckStatus, DocStatus, Flag
from .models import Application, CheckResult
from .required_documents import documents_for

Result = tuple[str, dict[str, Any]]
CHECKS: dict[str, Callable[[Application], Result]] = {}


def check(code: str) -> Callable[[Callable[[Application], Result]], Callable[..., Result]]:
    def register(fn: Callable[[Application], Result]) -> Callable[[Application], Result]:
        CHECKS[code] = fn
        return fn

    return register


def _age(born: date, today: date) -> int:
    return today.year - born.year - ((today.month, today.day) < (born.month, born.day))


@check("AGE")
def _owner_age(app: Application) -> Result:
    owner = app.applicant_person
    if owner is None or owner.date_of_birth is None:
        return CheckStatus.SKIPPED, {}
    today = timezone.localdate()
    minimum = rules.int_("MIN_AGE", today)
    age = _age(owner.date_of_birth, today)
    return (CheckStatus.PASS if age >= minimum else CheckStatus.FAIL), {
        "age": age,
        "minimum": minimum,
    }


@check("NID_LIMIT")
def _nid_limit(app: Application) -> Result:
    owner = app.applicant_person
    if owner is None or not owner.has_nid:
        return CheckStatus.SKIPPED, {"reason": "no NID"}
    from . import limits

    result = limits.check_nid(owner, exclude_application=app)
    status = CheckStatus.WARN if result.exceeds else CheckStatus.PASS
    return status, {"count": result.count, "limit": result.limit, "mode": result.mode}


@check("CHASSIS_FREE")
def _chassis_free(app: Application) -> Result:
    vehicle = app.vehicle
    if vehicle is None:
        return CheckStatus.SKIPPED, {}
    chassis = vehicle.chassis_master
    if chassis is None:
        return CheckStatus.WARN, {"reason": "not in the chassis master"}
    mine = str(chassis.reserved_by_application_id) == str(app.pk)
    used_by_this = chassis.used_by_vehicle_id == vehicle.pk
    ok = mine or used_by_this
    return (CheckStatus.PASS if ok else CheckStatus.FAIL), {"chassis_status": chassis.status}


@check("DUPLICATE")
def _duplicate(app: Application) -> Result:
    found = [f for f in (Flag.DUPLICATE_CHASSIS, Flag.DUPLICATE_MOTOR) if f in (app.flags or [])]
    return (CheckStatus.WARN if found else CheckStatus.PASS), {"flags": found}


@check("NID_MOCK")
def _nid_service(app: Application) -> Result:
    """What the NID service said about the owner (the mock in dev and tests): the person's
    verification mark, set by "Verify NID" or an officer."""
    owner = app.applicant_person
    if owner is None or not owner.has_nid:
        return CheckStatus.SKIPPED, {"reason": "no NID"}
    status = owner.nid_verify_status
    if status in ("API_VERIFIED", "MANUAL_VERIFIED"):
        return CheckStatus.PASS, {"status": status}
    if status == "FAILED":
        return CheckStatus.FAIL, {"status": status}
    return CheckStatus.WARN, {"status": status}


@check("DOC_QUALITY")
def _documents(app: Application) -> Result:
    """Every required document is there (a file, unless a reference is enough) and none was
    rejected by an officer."""
    docs = list(app.documents.all())
    missing = []
    for spec in documents_for(app.type):
        if not spec.required:
            continue
        have = [
            d
            for d in docs
            if d.doc_type == spec.doc_type
            and (not spec.subtype or d.subtype == spec.subtype)
            and (d.file_id or not spec.needs_file)
        ]
        if len(have) < spec.count:
            missing.append(spec.key)
    rejected = sum(1 for d in docs if d.status == DocStatus.REJECTED)
    if rejected:
        return CheckStatus.FAIL, {"missing": missing, "rejected": rejected}
    return (CheckStatus.WARN if missing else CheckStatus.PASS), {"missing": missing}


def run_all(app: Application) -> list[CheckResult]:
    """Run every registered check and keep the latest result per code."""
    now = timezone.now()
    out = []
    for code, fn in CHECKS.items():
        status, detail = fn(app)
        row, _ = CheckResult.objects.update_or_create(
            application=app, code=code, defaults={"status": status, "detail": detail, "run_at": now}
        )
        out.append(row)
    audit.record(  # codes and outcomes only: the details stay in the check rows
        actor=None,
        action=AuditAction.UPDATE,
        entity="workflow.check_result",
        entity_id=app.pk,
        after={"checks": {r.code: r.status for r in out}},
    )
    return out


def results_of(app: Application) -> list[dict[str, Any]]:
    return [
        {"code": r.code, "status": r.status, "detail": r.detail, "run_at": r.run_at}
        for r in app.check_results.all()
    ]
