"""Writing approval policies (Settings → Approval policies, ``settings.policies_manage``).

A policy is edited in place; applications already running keep their own snapshot of the steps, so
an edit only affects applications submitted afterwards. Only one policy per (type, zone) is active:
activating one deactivates the other. Policies are never deleted (history), only deactivated.
"""

from typing import Any

from django.db import transaction
from django.db.models import Max

from apps.core import audit
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.messages import message_pair
from apps.geo.models import OpZone
from apps.iam.models import Role

from . import engine
from .enums import ApplicationType, StageKind, StageOrganisation
from .models import ApprovalPolicy, ApprovalStep

# only these have a committee to go to (REVISION_X §8.1)
COMMITTEE_TYPES = (ApplicationType.MANUFACTURER_LICENCE, ApplicationType.MODEL_APPROVAL)


def _issues(steps: list[dict[str, Any]], application_type: str) -> None:
    issues = engine.validate_policy_steps(steps, application_type)
    if application_type not in COMMITTEE_TYPES:
        bn, en = message_pair("POLICY_COMMITTEE_TYPE")
        issues += [
            {"code": "POLICY_COMMITTEE_TYPE", "step": i, "message_bn": bn, "message_en": en}
            for i, s in enumerate(steps)
            if s.get("stage_kind") == StageKind.COMMITTEE
        ]
    if issues:
        raise BusinessRuleError.from_code("POLICY_INVALID", data={"issues": issues})


def _snapshot(policy: ApprovalPolicy) -> dict[str, Any]:
    return {
        "type": policy.application_type,
        "zone": str(policy.op_zone_id) if policy.op_zone_id else None,
        "version": policy.version,
        "is_active": policy.is_active,
        "steps": [
            {
                "no": s.step_no,
                "role": s.role.code if s.role else "",
                "stage": s.stage_kind,
                "code": s.code,
                "mode": s.mode,
                "n": s.min_approvals,
                "sla": s.sla_working_days,
                "gates": list(s.gates),
                "allow_reject": s.allow_reject,
            }
            for s in policy.steps.select_related("role")
        ],
    }


def _write_steps(policy: ApprovalPolicy, steps: list[dict[str, Any]], actor: Any) -> None:
    policy.steps.all().delete()
    for s in steps:
        row = ApprovalStep(
            policy=policy,
            step_no=s["step_no"],
            name_bn=s["name_bn"],
            name_en=s["name_en"],
            role=engine.role_of(s["role"]),
            mode=s.get("mode", "ANY_ONE"),
            min_approvals=s.get("min_approvals", 1),
            sla_working_days=s.get("sla_working_days", 5),
            gates=list(s.get("gates") or []),
            allow_reject=bool(s.get("allow_reject")),
            **{f: s.get(f) or "" for f in engine.STAGE_FIELDS if f != "stage_kind"},
            stage_kind=s.get("stage_kind") or StageKind.TASK,
        )
        if not row.organisation_kind:
            row.organisation_kind = StageOrganisation.DSCC
        row.stamp(actor)
        row.save()


def _deactivate_others(policy: ApprovalPolicy) -> None:
    ApprovalPolicy.objects.filter(
        application_type=policy.application_type, op_zone=policy.op_zone, is_active=True
    ).exclude(pk=policy.pk).update(is_active=False)


def create_policy(*, actor: Any, data: dict[str, Any], request: Any = None) -> ApprovalPolicy:
    _issues(data["steps"], data["application_type"])
    zone = OpZone.objects.filter(pk=data["op_zone"]).first() if data.get("op_zone") else None
    if data.get("op_zone") and zone is None:
        raise BusinessRuleError.from_code("POLICY_NOT_FOUND")
    with transaction.atomic():
        latest = ApprovalPolicy.objects.filter(
            application_type=data["application_type"], op_zone=zone
        ).aggregate(m=Max("version"))["m"]
        policy = ApprovalPolicy(
            application_type=data["application_type"],
            op_zone=zone,
            version=(latest or 0) + 1,
            is_active=False,  # switched on below, after the old one is off
            name_bn=data["name_bn"],
            name_en=data["name_en"],
        )
        policy.stamp(actor)
        policy.save()
        _write_steps(policy, data["steps"], actor)
        if data.get("is_active", True):
            _deactivate_others(policy)
            policy.is_active = True
            policy.save(update_fields=["is_active", "updated_at"])
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="workflow.approval_policy",
            entity_id=policy.pk,
            after=_snapshot(policy),
            request=request,
        )
    return policy


def update_policy(
    *, actor: Any, policy: ApprovalPolicy, data: dict[str, Any], request: Any = None
) -> ApprovalPolicy:
    """Replace the names and steps (running applications are unaffected)."""
    _issues(data["steps"], policy.application_type)
    with transaction.atomic():
        locked = ApprovalPolicy.objects.select_for_update().get(pk=policy.pk)
        before = _snapshot(locked)
        locked.name_bn = data["name_bn"]
        locked.name_en = data["name_en"]
        locked.stamp(actor)
        locked.save()
        _write_steps(locked, data["steps"], actor)
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="workflow.approval_policy",
            entity_id=locked.pk,
            before=before,
            after=_snapshot(locked),
            request=request,
        )
    return locked


def set_active(
    *, actor: Any, policy: ApprovalPolicy, active: bool, request: Any = None
) -> ApprovalPolicy:
    with transaction.atomic():
        locked = ApprovalPolicy.objects.select_for_update().get(pk=policy.pk)
        before = {"is_active": locked.is_active}
        if active:
            _issues(
                [
                    {
                        "step_no": s.step_no,
                        "role": s.role,
                        "mode": s.mode,
                        "min_approvals": s.min_approvals,
                        "sla_working_days": s.sla_working_days,
                        "gates": list(s.gates),
                        # the stage columns decide which steps are officer tasks (W5.1): a payment,
                        # booking or system step has no role
                        "stage_kind": s.stage_kind or "TASK",
                        "organisation_kind": s.organisation_kind or "DSCC",
                        "done_state": s.done_state,
                        "code": s.code,
                        "fee_code": s.fee_code,
                        "system_action": s.system_action,
                        "entry_state": s.entry_state,
                        "reject_state": s.reject_state,
                    }
                    for s in locked.steps.select_related("role")
                ],
                locked.application_type,
            )
            _deactivate_others(locked)
        locked.is_active = active
        locked.stamp(actor)
        locked.save()
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="workflow.approval_policy",
            entity_id=locked.pk,
            before=before,
            after={"is_active": active},
            request=request,
        )
    return locked


def roles_for_editor() -> list[dict[str, Any]]:
    return [
        {
            "id": str(r.pk),
            "code": r.code,
            "name_bn": r.name_bn,
            "name_en": r.name_en,
            "rank": r.rank,
        }
        for r in Role.objects.filter(is_active=True).order_by("-rank", "code")
    ]
