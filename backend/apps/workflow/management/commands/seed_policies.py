# ruff: noqa: RUF001  (Bangla digits in step names)
"""Seed the default approval policies (docs/RBAC.md §5). Idempotent: an application type that
already has an active all-zones policy is left alone (edit it in Settings → Approval policies).

W5.1: a new registration runs the NEW_REGISTRATION chain of REVISION_W §2 (form fee → submit →
fitness fee → booking → inspection → countersign → Form-4 → registration fee → DSCC verification →
final approval → issuance → collection). An active NEW policy from before W5.1 (no payment stage)
is replaced by it as a new version; the old one stays, inactive (policies are never deleted)."""

from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.iam.models import Role
from apps.workflow.enums import (
    ApplicationState,
    ApplicationType,
    StageKind,
    StageOrganisation,
    StepMode,
)
from apps.workflow.models import ApprovalPolicy, ApprovalStep

# step_no, name_bn, name_en, role, mode, sla working days, gates
Step = tuple[int, str, str, str, str, int, list[str]]

REVIEW: Step = (
    1,
    "নথি ও এনআইডি যাচাই",
    "Document and NID verification",
    "verification_officer",
    StepMode.ANY_ONE,
    5,
    ["DOCS_VERIFIED"],
)
INSPECT: Step = (
    2,
    "কারিগরি পরিদর্শন",
    "Technical inspection",
    "police_inspector",
    StepMode.ANY_ONE,
    10,
    ["INSPECTION_PASSED"],
)
TRAFFIC: Step = (
    3,
    "ট্রাফিক প্রতিস্বাক্ষর",
    "Traffic countersign",
    "police_countersigner",
    StepMode.ANY_ONE,
    7,
    ["FITNESS_COUNTERSIGNED"],
)
APPROVE: Step = (
    4,
    "চূড়ান্ত অনুমোদন",
    "Final approval",
    "cro",
    StepMode.ANY_ONE,
    5,
    ["DOCS_VERIFIED", "FEE_PAID", "NID_LIMIT_OK", "QUOTA_AVAILABLE"],
)


def _one(no: int, bn: str, en: str, role: str, days: int = 5) -> Step:
    return (no, bn, en, role, StepMode.ANY_ONE, days, [])


DEFAULTS: dict[str, tuple[str, str, list[Step]]] = {
    ApplicationType.NEW: ("নতুন নিবন্ধন", "New registration", [REVIEW, INSPECT, TRAFFIC, APPROVE]),
    ApplicationType.REGULARISE: (
        "নিয়মিতকরণ",
        "Regularisation",
        [REVIEW, INSPECT, TRAFFIC, APPROVE],
    ),
    ApplicationType.TRANSFER: (
        "মালিকানা হস্তান্তর",
        "Ownership transfer",
        [
            (
                1,
                REVIEW[1],
                REVIEW[2],
                "verification_officer",
                StepMode.ANY_ONE,
                5,
                ["DOCS_VERIFIED"],
            ),
            (2, APPROVE[1], APPROVE[2], "cro", StepMode.ANY_ONE, 5, []),
        ],
    ),
    ApplicationType.DUPLICATE_PLATE: (
        "ডুপ্লিকেট প্লেট",
        "Duplicate plate",
        [_one(1, "কর্মকর্তা", "Officer", "officer")],
    ),
    ApplicationType.DUPLICATE_BLUE_BOOK: (
        "ডুপ্লিকেট ব্লু-বুক",
        "Duplicate Blue Book",
        [_one(1, "কর্মকর্তা", "Officer", "officer")],
    ),
    ApplicationType.CANCEL: (
        "নিবন্ধন বাতিল",
        "Cancellation",
        [
            _one(1, "কর্মকর্তা", "Officer", "officer"),
            _one(2, "চূড়ান্ত অনুমোদন", "Final approval", "cro"),
        ],
    ),
    ApplicationType.DRIVER_CARD: (
        "চালক কার্ড",
        "Driver card",
        [_one(1, "কর্মকর্তা", "Officer", "officer")],
    ),
}
S = ApplicationState


# W8.1: services after registration — apply → pay → DSCC verification → done (no police, no CRO).
# Each service type gets one all-zones policy: a payment stage (its own fee) then a DSCC
# verification task whose done state ends the application at COLLECTED.
SERVICE_POLICIES: dict[str, list[dict]] = {}
for _app_type, _fee in (
    (ApplicationType.OWNER_CHANGE, "OWNER_CHANGE"),
    (ApplicationType.VEHICLE_CHANGE, "VEHICLE_CHANGE"),
    (ApplicationType.DRIVER_CHANGE, "DRIVER_CHANGE"),
):
    SERVICE_POLICIES[_app_type] = [
        dict(
            code="SERVICE_FEE",
            name_bn="সেবার ফি",
            name_en="Service fee",
            stage_kind=StageKind.PAYMENT,
            organisation_kind="DSCC",
            fee_code=_fee,
            entry_state="",
            done_state=S.UNDER_DSCC_VERIFICATION,
        ),
        dict(
            code="VERIFICATION",
            name_bn="ডিএসসিসি যাচাই",
            name_en="DSCC verification",
            stage_kind=StageKind.TASK,
            organisation_kind="DSCC",
            role="verification_officer",
            entry_state=S.UNDER_DSCC_VERIFICATION,
            done_state=S.REGISTERED,
        ),
    ]


def seed_service_policies(stdout: Any = None) -> int:
    """Seed the W8.1 service policies (safe to run again). Returns how many were created."""
    created = 0
    for app_type, steps in SERVICE_POLICIES.items():
        if ApprovalPolicy.objects.filter(
            application_type=app_type, op_zone__isnull=True, is_active=True
        ).exists():
            continue
        codes = {st["role"] for st in steps if st.get("role")}
        roles = {r.code: r for r in Role.objects.filter(code__in=codes)}
        if codes - set(roles):
            if stdout is not None:
                stdout.write(
                    f"{app_type}: roles missing {sorted(codes - set(roles))} (run seed_roles)"
                )
            continue
        with transaction.atomic():
            policy = ApprovalPolicy.objects.create(
                application_type=app_type,
                version=1,
                name_bn=steps[0]["name_bn"],
                name_en=steps[0]["name_en"],
            )
            for no, st in enumerate(steps, start=1):
                ApprovalStep.objects.create(
                    policy=policy,
                    step_no=no,
                    name_bn=st["name_bn"],
                    name_en=st["name_en"],
                    role=roles.get(st.get("role", "")),
                    mode=StepMode.ANY_ONE,
                    sla_working_days=st.get("sla", 5),
                    gates=st.get("gates", []),
                    allow_reject=st.get("allow_reject", False),
                    code=st.get("code", ""),
                    stage_kind=st.get("stage_kind", StageKind.TASK),
                    organisation_kind=st.get("organisation_kind", StageOrganisation.DSCC),
                    fee_code=st.get("fee_code", ""),
                    entry_state=st.get("entry_state", ""),
                    done_state=st.get("done_state", ""),
                )
            created += 1
    return created


NEW_REGISTRATION: list[dict] = [
    dict(code="FORM_FEE", name_bn="ফরম কেনা", name_en="Buy the form", stage_kind=StageKind.PAYMENT,
         organisation_kind="CITIZEN", fee_code="FORM", done_state=S.FORM_BOUGHT),
    dict(code="SUBMIT", name_bn="ফরম-১ জমা", name_en="Submit Form-1", stage_kind=StageKind.TASK,
         organisation_kind="CITIZEN"),
    dict(code="FITNESS_FEE", name_bn="ফিটনেস ফি", name_en="Fitness fee",
         stage_kind=StageKind.PAYMENT, organisation_kind="POLICE", fee_code="FITNESS",
         entry_state=S.FITNESS_FEE_DUE, done_state=S.FITNESS_FEE_PAID),
    dict(code="BOOKING", name_bn="পরিদর্শনের সময়", name_en="Inspection booking",
         stage_kind=StageKind.BOOKING, organisation_kind="POLICE",
         done_state=S.INSPECTION_SCHEDULED),
    dict(code="INSPECTION", name_bn="কারিগরি পরিদর্শন", name_en="Technical inspection",
         stage_kind=StageKind.TASK, organisation_kind="POLICE", role="police_inspector", sla=10,
         gates=["INSPECTION_PASSED"], allow_reject=True, entry_state=S.INSPECTION_SCHEDULED,
         done_state=S.AWAITING_COUNTERSIGN,
         reject_state=S.FITNESS_FAILED),
    dict(code="COUNTERSIGN", name_bn="ট্রাফিক প্রতিস্বাক্ষর", name_en="Traffic countersign",
         stage_kind=StageKind.TASK, organisation_kind="POLICE", role="police_countersigner",
         sla=7, gates=["FITNESS_COUNTERSIGNED"], entry_state=S.AWAITING_COUNTERSIGN,
         done_state=S.FITNESS_COMPLETED),
    dict(code="FITNESS_DOCS", name_bn="ফরম-৪ ও ফরম-১", name_en="Form-4 and Form-1",
         stage_kind=StageKind.SYSTEM, organisation_kind="SYSTEM",
         system_action="FITNESS_DOCUMENTS"),
    dict(code="REG_FEE", name_bn="নিবন্ধন ফি", name_en="Registration fee",
         stage_kind=StageKind.PAYMENT, organisation_kind="CITIZEN", fee_code="REG_BY_SEATS",
         entry_state=S.REGISTRATION_FEE_DUE, done_state=S.REGISTRATION_FEE_PAID),
    dict(code="VERIFICATION", name_bn="ডিএসসিসি যাচাই", name_en="DSCC verification",
         stage_kind=StageKind.TASK, organisation_kind="DSCC", role="verification_officer",
         gates=["DOCS_VERIFIED"], allow_reject=True, auto_skip_rule="STRAIGHT_THROUGH_TO_CRO",
         entry_state=S.UNDER_DSCC_VERIFICATION),
    dict(code="FINAL_APPROVAL", name_bn="চূড়ান্ত অনুমোদন", name_en="Final approval",
         stage_kind=StageKind.TASK, organisation_kind="DSCC", role="cro",
         gates=["FEE_PAID", "NID_LIMIT_OK", "QUOTA_AVAILABLE"],
         entry_state=S.AWAITING_FINAL_APPROVAL, done_state=S.REGISTERED),
    dict(code="ISSUANCE", name_bn="নিবন্ধন ইস্যু", name_en="Issuance",
         stage_kind=StageKind.SYSTEM, organisation_kind="SYSTEM", system_action="ISSUANCE"),
    dict(code="COLLECTION", name_bn="হস্তান্তর", name_en="Collection",
         stage_kind=StageKind.TASK, organisation_kind="DSCC", role="collection_desk",
         gates=["HANDED_OVER"],  # W7.2: only the OTP handover finishes it, never a click
         entry_state=S.READY_FOR_COLLECTION, done_state=S.COLLECTED),
]  # fmt: skip


# W6.3: the yearly fitness renewal: fitness fee → booking → inspection → countersign → Form-4. It
# has no DSCC step and no decision: the countersigned certificate is the result.
FITNESS_RENEWAL: list[dict] = [
    dict(code="FITNESS_FEE", name_bn="ফিটনেস ফি", name_en="Fitness fee",
         stage_kind=StageKind.PAYMENT, organisation_kind="POLICE", fee_code="FITNESS",
         entry_state=S.FITNESS_FEE_DUE, done_state=S.FITNESS_FEE_PAID),
    dict(code="BOOKING", name_bn="পরিদর্শনের সময়", name_en="Inspection booking",
         stage_kind=StageKind.BOOKING, organisation_kind="POLICE",
         done_state=S.INSPECTION_SCHEDULED),
    dict(code="INSPECTION", name_bn="কারিগরি পরিদর্শন", name_en="Technical inspection",
         stage_kind=StageKind.TASK, organisation_kind="POLICE", role="police_inspector", sla=10,
         gates=["INSPECTION_PASSED"], allow_reject=True, entry_state=S.INSPECTION_SCHEDULED,
         done_state=S.AWAITING_COUNTERSIGN, reject_state=S.FITNESS_FAILED),
    dict(code="COUNTERSIGN", name_bn="ট্রাফিক প্রতিস্বাক্ষর", name_en="Traffic countersign",
         stage_kind=StageKind.TASK, organisation_kind="POLICE", role="police_countersigner",
         sla=7, gates=["FITNESS_COUNTERSIGNED"], entry_state=S.AWAITING_COUNTERSIGN,
         done_state=S.FITNESS_COMPLETED),
    dict(code="FITNESS_DOCS", name_bn="ফরম-৪", name_en="Form-4",
         stage_kind=StageKind.SYSTEM, organisation_kind="SYSTEM",
         system_action="FITNESS_DOCUMENTS"),
]  # fmt: skip


def _is_new_registration_chain(policy: ApprovalPolicy) -> bool:
    return policy.steps.filter(stage_kind=StageKind.PAYMENT).exists()


def _seed_chain(
    app_type: str,
    name_bn: str,
    name_en: str,
    steps: list[dict],
    stdout: Any = None,
) -> bool:
    """Make a stage chain the active all-zones policy of ``app_type``. A policy that already has
    payment stages is left alone; an older one is closed and replaced by a new version. Returns
    True when a policy was created."""
    current = ApprovalPolicy.objects.filter(
        application_type=app_type, op_zone__isnull=True, is_active=True
    ).first()
    if current is not None and _is_new_registration_chain(current):
        # W7.2: an active chain made before the handover keeps its steps but gets the gate
        for step in current.steps.filter(code="COLLECTION"):
            if "HANDED_OVER" not in step.gates:
                step.gates = [*step.gates, "HANDED_OVER"]
                step.save(update_fields=["gates", "updated_at"])
        # the copies on applications already on the way carry the gate too (W7 audit)
        from apps.workflow.models import ApplicationStep

        for copy in ApplicationStep.objects.filter(code="COLLECTION").exclude(status="DONE"):
            if "HANDED_OVER" not in copy.gates:
                copy.gates = [*copy.gates, "HANDED_OVER"]
                copy.save(update_fields=["gates", "updated_at"])
        return False
    codes = {st["role"] for st in steps if st.get("role")}
    roles = {r.code: r for r in Role.objects.filter(code__in=codes)}
    if codes - set(roles):
        if stdout is not None:
            stdout.write(f"{app_type}: roles missing {sorted(codes - set(roles))} (run seed_roles)")
        return False
    with transaction.atomic():
        version = 1
        if current is not None:
            current.is_active = False
            current.save(update_fields=["is_active", "updated_at"])
            version = current.version + 1
        policy = ApprovalPolicy.objects.create(
            application_type=app_type, version=version, name_bn=name_bn, name_en=name_en
        )
        for no, st in enumerate(steps, start=1):
            extra = {k: st[k] for k in (
                "code", "stage_kind", "organisation_kind", "fee_code", "auto_skip_rule",
                "system_action", "entry_state", "done_state", "reject_state",
            ) if k in st}  # fmt: skip
            ApprovalStep.objects.create(
                policy=policy,
                step_no=no,
                name_bn=st["name_bn"],
                name_en=st["name_en"],
                role=roles.get(st.get("role", "")),
                mode=StepMode.ANY_ONE,
                sla_working_days=st.get("sla", 5),
                gates=st.get("gates", []),
                allow_reject=st.get("allow_reject", False),
                **extra,
            )
    return True


def seed_new_registration(stdout: Any = None) -> bool:
    """Make the NEW_REGISTRATION chain the active all-zones policy for NEW. Returns True when a
    policy was created."""
    return _seed_chain(
        ApplicationType.NEW, "নতুন নিবন্ধন", "New registration", NEW_REGISTRATION, stdout
    )


def seed_fitness_renewal(stdout: Any = None) -> bool:
    """The FITNESS_RENEWAL chain (W6.3), the active all-zones policy for that type."""
    return _seed_chain(
        ApplicationType.FITNESS_RENEWAL,
        "ফিটনেস নবায়ন",
        "Fitness renewal",
        FITNESS_RENEWAL,
        stdout,
    )


class Command(BaseCommand):
    help = "Seed the default approval policies (safe to run again)."

    def handle(self, *args: Any, **options: Any) -> None:
        created = int(seed_new_registration(self.stderr))
        created += int(seed_fitness_renewal(self.stderr))
        for app_type, (name_bn, name_en, steps) in DEFAULTS.items():
            if app_type in (ApplicationType.NEW, ApplicationType.FITNESS_RENEWAL):
                continue  # the stage chains above
            if ApprovalPolicy.objects.filter(
                application_type=app_type, op_zone__isnull=True, is_active=True
            ).exists():
                continue
            roles = {r.code: r for r in Role.objects.filter(code__in={s[3] for s in steps})}
            missing = {s[3] for s in steps} - set(roles)
            if missing:  # roles are seeded before policies; say so rather than seed half a chain
                self.stderr.write(f"{app_type}: roles missing {sorted(missing)} (run seed_roles)")
                continue
            with transaction.atomic():
                policy = ApprovalPolicy.objects.create(
                    application_type=app_type, name_bn=name_bn, name_en=name_en
                )
                for no, step_bn, step_en, role, mode, days, gate_list in steps:
                    ApprovalStep.objects.create(
                        policy=policy,
                        step_no=no,
                        name_bn=step_bn,
                        name_en=step_en,
                        role=roles[role],
                        mode=mode,
                        sla_working_days=days,
                        gates=gate_list,
                    )
            created += 1
        created += seed_service_policies(self.stderr)
        self.stdout.write(f"seed_policies: {created} created")
