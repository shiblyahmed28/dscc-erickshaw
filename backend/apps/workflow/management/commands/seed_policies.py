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
from django.utils import timezone

from apps.iam.models import Role
from apps.workflow.enums import (
    RETIRED_TYPES,
    ApplicationState,
    ApplicationType,
    StageKind,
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
# verification task. A transfer is one of them (REVISION_W §3); its signed consent must be
# verified before the officer can approve.
SERVICES: tuple[tuple[str, str, str, str, list[str]], ...] = (
    (ApplicationType.OWNER_CHANGE, "OWNER_CHANGE", "মালিকের তথ্য পরিবর্তন",
     "Owner data change", []),
    (ApplicationType.VEHICLE_CHANGE, "VEHICLE_CHANGE", "যানবাহনের তথ্য পরিবর্তন",
     "Vehicle data change", []),
    (ApplicationType.DRIVER_CHANGE, "DRIVER_CHANGE", "চালক পরিবর্তন", "Driver change", []),
    (ApplicationType.TRANSFER, "TRANSFER", "মালিকানা হস্তান্তর", "Ownership transfer",
     ["DOCS_VERIFIED"]),
)  # fmt: skip


def _service_steps(fee: str, gates: list[str]) -> list[dict]:
    return [
        dict(
            code="SERVICE_FEE",
            name_bn="সেবার ফি",
            name_en="Service fee",
            stage_kind=StageKind.PAYMENT,
            organisation_kind="DSCC",
            fee_code=fee,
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
            gates=gates,
            allow_reject=True,
            entry_state=S.UNDER_DSCC_VERIFICATION,
            done_state=S.REGISTERED,
        ),
    ]


def seed_service_policies(stdout: Any = None) -> int:
    """Seed the service chains (safe to run again). An older chain without a payment stage, such
    as the P3.5 transfer with its CRO step, is closed and replaced by a new version; requests
    already on the way keep the steps they started with. Returns how many were created."""
    return sum(
        _seed_chain(app_type, name_bn, name_en, _service_steps(fee, gates), stdout)
        for app_type, fee, name_bn, name_en, gates in SERVICES
    )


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


def seed_regularise(stdout: Any = None) -> bool:
    """X1.4 (Rule 4(13)): an e-rickshaw already on the road goes through the same chain as a new
    one (form fee → fitness → registration fee → verification → decision → issuance). The old
    unstaged REGULARISE policy is closed and replaced by a new version."""
    return _seed_chain(
        ApplicationType.REGULARISE, "নিয়মিতকরণ", "Regularisation", NEW_REGISTRATION, stdout
    )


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
    *,
    replace: bool = False,
) -> bool:
    """Make a stage chain the active all-zones policy of ``app_type``. A policy that already has
    payment stages is left alone; an older one is closed and replaced by a new version. Returns
    True when a policy was created."""
    current = ApprovalPolicy.objects.filter(
        application_type=app_type, op_zone__isnull=True, is_active=True
    ).first()
    if current is not None and not replace and _is_new_registration_chain(current):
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


# X3.2: licence applications. The application fee is paid before the form (outside the chain);
# the chain is submit → verification → decision → licence fee (where one exists) → ISSUE_LICENCE.
# X3.3, X3.4 and the modules (X5 to X7) add appointments, checklists and committee rounds to them.
def _licence_steps(
    licence_fee: str = "", *, verifier: str = "verification_officer", committee: bool = False
) -> list[dict]:
    after_decision = S.LICENCE_FEE_DUE if licence_fee else S.AWAITING_ISSUE
    steps: list[dict] = [
        dict(
            code="SUBMIT",
            name_bn="আবেদন জমা",
            name_en="Submit the application",
            stage_kind=StageKind.TASK,
            organisation_kind="CITIZEN",
            done_state=S.SUBMITTED,
        ),
        dict(
            code="VERIFICATION",
            name_bn="তথ্য ও নথি যাচাই",
            name_en="Verification",
            stage_kind=StageKind.TASK,
            organisation_kind="DSCC",
            role=verifier,
            gates=["DOCS_VERIFIED"],
            allow_reject=True,
            entry_state=S.UNDER_VERIFICATION,
        ),
        dict(
            code="DECISION",
            name_bn="সিদ্ধান্ত",
            name_en="Decision",
            stage_kind=StageKind.TASK,
            organisation_kind="DSCC",
            role="cro",
            allow_reject=True,
            entry_state=S.AWAITING_DECISION,
            done_state=after_decision,
        ),
    ]
    if committee:  # the committee's chair decides, not an officer (REVISION_X §8.1)
        steps[-1:] = [
            dict(
                code="COMMITTEE_DOCUMENTS",
                name_bn="কমিটির নথি পর্যালোচনা",
                name_en="Committee document review",
                stage_kind=StageKind.COMMITTEE,
                organisation_kind="COMMITTEE",
                allow_reject=True,
                entry_state=S.UNDER_COMMITTEE_REVIEW,
            ),
            dict(  # X5.2: after the factory visit and the model test
                code="COMMITTEE_POST_VISIT",
                name_bn="পরিদর্শন-পরবর্তী কমিটির সিদ্ধান্ত",
                name_en="Committee decision after the visit",
                stage_kind=StageKind.COMMITTEE,
                organisation_kind="COMMITTEE",
                allow_reject=True,
                gates=["VISIT_DONE", "CHECKLISTS_PASSED"],
                entry_state=S.UNDER_COMMITTEE_REVIEW,
                done_state=after_decision,
            ),
        ]
    if licence_fee:
        steps.append(
            dict(
                code="LICENCE_FEE",
                name_bn="লাইসেন্স ফি",
                name_en="Licence fee",
                stage_kind=StageKind.PAYMENT,
                organisation_kind="CITIZEN",
                fee_code=licence_fee,
                entry_state=S.LICENCE_FEE_DUE,
                done_state=S.AWAITING_ISSUE,
            )
        )
    steps.append(
        dict(
            code="ISSUE",
            name_bn="লাইসেন্স ইস্যু",
            name_en="Issue the licence",
            stage_kind=StageKind.SYSTEM,
            organisation_kind="SYSTEM",
            system_action="ISSUE_LICENCE",
            done_state=S.ISSUED,
        )
    )
    return steps


def _driving_chain() -> list[dict]:
    """X6.1: the driving licence application is the learner permit. It is the one chain whose
    fee is paid after the submit (the prompt's Decisions table): the form opens at once and the
    learner fee (``DL_LEARNER``) is a stage of its own. Submit → learner fee → DSCC verification
    (the licence verification officer approves, returns or rejects) → the learner permit.

    X6.2 adds the exam **after** the permit (ADR-X53, the human's decision of 2026-12-04): the
    permit must be valid while the applicant sits the exam, and a retake costs no fee. The exam
    gates the driving licence, not the permit.

    X6.3 closes the loop: the applicant who passed pays the driving licence fee (``DL_LIC``), the
    issuing officer approves or disapproves with a reason, and the **DRIVING** licence is issued
    (the learner permit is closed). The chain therefore issues **twice** — the permit first, the
    driving licence at the end — which is what the driving issuer decides by asking the
    application which licence it already holds."""
    return [
        dict(
            code="SUBMIT",
            name_bn="আবেদন জমা",
            name_en="Submit the application",
            stage_kind=StageKind.TASK,
            organisation_kind="CITIZEN",
            done_state=S.SUBMITTED,
        ),
        dict(
            code="LEARNER_FEE",
            name_bn="শিক্ষানবিশ ফি",
            name_en="Learner permit fee",
            stage_kind=StageKind.PAYMENT,
            organisation_kind="CITIZEN",
            fee_code="DL_LEARNER",
            entry_state=S.LICENCE_FEE_DUE,
            done_state=S.AWAITING_ISSUE,
        ),
        dict(
            code="VERIFICATION",
            name_bn="তথ্য ও নথি যাচাই",
            name_en="Verification",
            stage_kind=StageKind.TASK,
            organisation_kind="DSCC",
            role="licence_verification_officer",
            gates=["DOCS_VERIFIED"],
            allow_reject=True,
            entry_state=S.UNDER_VERIFICATION,
            done_state=S.AWAITING_ISSUE,
        ),
        dict(
            code="ISSUE",
            name_bn="শিক্ষানবিশ অনুমতিপত্র ইস্যু",
            name_en="Issue the learner permit",
            stage_kind=StageKind.SYSTEM,
            organisation_kind="SYSTEM",
            system_action="ISSUE_LICENCE",
            done_state=S.ISSUED,
        ),
        dict(
            code="EXAM",
            name_bn="ড্রাইভিং পরীক্ষা",
            name_en="Driving exam",
            stage_kind=StageKind.TASK,
            organisation_kind="DSCC",
            role="dl_examiner",
            gates=["EXAM_SETTLED"],
            allow_reject=True,
            # the step waits for the examiner to give a time: the application stays ISSUED (the
            # permit is held) until the exam is booked, then it is EXAM_SCHEDULED
            done_state=S.EXAM_PASSED,
        ),
        dict(
            code="LICENCE_FEE",
            name_bn="ড্রাইভিং লাইসেন্স ফি",
            name_en="Driving licence fee",
            stage_kind=StageKind.PAYMENT,
            organisation_kind="CITIZEN",
            fee_code="DL_LIC",
            entry_state=S.LICENCE_FEE_DUE,
            done_state=S.AWAITING_ISSUE,
        ),
        dict(
            code="DECISION",
            name_bn="ড্রাইভিং লাইসেন্স ইস্যুর সিদ্ধান্ত",
            name_en="Driving licence decision",
            stage_kind=StageKind.TASK,
            organisation_kind="DSCC",
            role="dl_issuing_officer",
            allow_reject=True,
            entry_state=S.AWAITING_DECISION,
            done_state=S.AWAITING_ISSUE,
        ),
        dict(
            code="ISSUE_LICENCE",
            name_bn="ড্রাইভিং লাইসেন্স ইস্যু",
            name_en="Issue the driving licence",
            stage_kind=StageKind.SYSTEM,
            organisation_kind="SYSTEM",
            system_action="ISSUE_LICENCE",
            done_state=S.ISSUED,
        ),
    ]


def _garage_chain() -> list[dict]:
    """X7.2: the garage and charging point licence application, end to end.

    Submit → verification (the licence verification officer checks the documents: the mock NID
    check, the premises, the papers) → the **site visit** (the garage inspector books the visit,
    fills the site checklist and signs it) → the **CRO's decision** → the **licence fee** → the
    issue (REVISION_X §8.4 items 3 and 4).

    Two things are special about this chain:

    * the **SITE_VISIT** step has no entry state: the application waits for the inspector to give
      a date, so it stays ``AWAITING_ISSUE`` (the generic word for "the DSCC has it now") until
      the visit is booked;
    * the **LICENCE_FEE** step's fee lines depend on the ticks (a garage and/or a charging point),
      so the invoice carries ``GAR_LIC`` and/or ``CHG_LIC`` — the garage module owns that list
      (``garage.kinds.fee_codes``).
    """
    return [
        dict(
            code="SUBMIT",
            name_bn="আবেদন জমা",
            name_en="Submit the application",
            stage_kind=StageKind.TASK,
            organisation_kind="CITIZEN",
            done_state=S.SUBMITTED,
        ),
        dict(
            code="VERIFICATION",
            name_bn="তথ্য ও নথি যাচাই",
            name_en="Verification",
            stage_kind=StageKind.TASK,
            organisation_kind="DSCC",
            role="licence_verification_officer",
            gates=["DOCS_VERIFIED"],
            allow_reject=True,
            entry_state=S.UNDER_VERIFICATION,
            done_state=S.AWAITING_ISSUE,
        ),
        dict(
            code="SITE_VISIT",
            name_bn="প্রতিষ্ঠান পরিদর্শন",
            name_en="Site visit",
            stage_kind=StageKind.TASK,
            organisation_kind="DSCC",
            role="garage_inspector",
            allow_reject=True,
            # the step waits for the inspector to give a date: the application stays as it is
            # until the visit is booked
            done_state=S.AWAITING_ISSUE,
        ),
        dict(
            code="DECISION",
            name_bn="গ্যারেজ লাইসেন্স সিদ্ধান্ত",
            name_en="Garage licence decision",
            stage_kind=StageKind.TASK,
            organisation_kind="DSCC",
            role="cro",
            allow_reject=True,
            # the visit and the checklists must be behind the decision (REVISION_X §8.4 item 3)
            gates=["VISIT_DONE", "CHECKLISTS_PASSED"],
            entry_state=S.AWAITING_DECISION,
            done_state=S.LICENCE_FEE_DUE,
        ),
        dict(
            code="LICENCE_FEE",
            name_bn="লাইসেন্স ফি",
            name_en="Licence fee",
            stage_kind=StageKind.PAYMENT,
            organisation_kind="CITIZEN",
            # the lines of the invoice depend on the ticks: ``GAR_LIC`` and/or ``CHG_LIC``
            fee_code="GAR_LIC",
            entry_state=S.LICENCE_FEE_DUE,
            done_state=S.AWAITING_ISSUE,
        ),
        dict(
            code="ISSUE",
            name_bn="লাইসেন্স ইস্যু",
            name_en="Issue the licence",
            stage_kind=StageKind.SYSTEM,
            organisation_kind="SYSTEM",
            system_action="ISSUE_LICENCE",
            done_state=S.ISSUED,
        ),
    ]


LICENCE_CHAINS: tuple[tuple[str, str, str, str], ...] = (
    (ApplicationType.MANUFACTURER_LICENCE, "প্রস্তুতকারক লাইসেন্স", "Manufacturer licence", "MFR_LIC"),
    (ApplicationType.MODEL_APPROVAL, "মডেল অনুমোদন", "Model approval", ""),
    (ApplicationType.DRIVING_LICENCE, "শিক্ষানবিশ অনুমতিপত্র", "Learner permit", ""),
    (ApplicationType.GARAGE_LICENCE, "গ্যারেজ ও চার্জিং লাইসেন্স", "Garage and charging licence",
     "GAR_LIC"),
    (ApplicationType.LICENCE_RENEWAL, "লাইসেন্স নবায়ন", "Licence renewal", ""),
)  # fmt: skip


def _model_chain() -> list[dict]:
    """X5.3: submit → verification → one committee round (the model test; a factory visit only
    when ``MODEL_APPROVAL_REQUIRES_VISIT``) → issue. No licence fee."""
    steps = _licence_steps("", verifier="licence_verification_officer")
    steps[2:3] = [
        dict(
            code="COMMITTEE_MODEL",
            name_bn="কমিটির মডেল পর্যালোচনা ও সিদ্ধান্ত",
            name_en="Committee model review and decision",
            stage_kind=StageKind.COMMITTEE,
            organisation_kind="COMMITTEE",
            allow_reject=True,
            gates=["VISIT_DONE", "CHECKLISTS_PASSED"],
            entry_state=S.UNDER_COMMITTEE_REVIEW,
            done_state=S.AWAITING_ISSUE,
        )
    ]
    return steps


def _licence_chain(app_type: str, fee: str) -> list[dict]:
    if app_type == ApplicationType.MANUFACTURER_LICENCE:
        return _licence_steps(fee, verifier="licence_verification_officer", committee=True)
    if app_type == ApplicationType.MODEL_APPROVAL:
        return _model_chain()
    if app_type == ApplicationType.DRIVING_LICENCE:
        return _driving_chain()  # X6.1: the learner permit, its own chain
    if app_type == ApplicationType.GARAGE_LICENCE:
        return _garage_chain()  # X7.1: the application and the verification; X7.2 the visit
    return _licence_steps(fee)


# manufacturer chains seeded earlier, as (step code, role): X3.2's generic one and X5.1's
_OLD_MANUFACTURER_CHAINS = (
    [
        ("SUBMIT", ""),
        ("VERIFICATION", "verification_officer"),
        ("DECISION", "cro"),
        ("LICENCE_FEE", ""),
        ("ISSUE", ""),
    ],
    [
        ("SUBMIT", ""),
        ("VERIFICATION", "licence_verification_officer"),
        ("COMMITTEE_DOCUMENTS", ""),
        ("LICENCE_FEE", ""),
        ("ISSUE", ""),
    ],
)


# X3.2's generic model approval chain (an officer decided; X5.3 replaced it)
_OLD_MODEL_CHAINS = (
    [("SUBMIT", ""), ("VERIFICATION", "verification_officer"), ("DECISION", "cro"), ("ISSUE", "")],
)


# X3.2's generic driving licence chain (the driving licence itself; X6.1 replaced it with the
# learner permit chain), X6.1's learner permit chain and X6.2's chain with the exam after the
# permit (X6.3 added the licence fee, the decision and the second issue)
_OLD_DRIVING_CHAINS = (
    [
        ("SUBMIT", ""),
        ("VERIFICATION", "verification_officer"),
        ("DECISION", "cro"),
        ("LICENCE_FEE", ""),
        ("ISSUE", ""),
    ],
    [
        ("SUBMIT", ""),
        ("LEARNER_FEE", ""),
        ("VERIFICATION", "licence_verification_officer"),
        ("ISSUE", ""),
    ],
    [
        ("SUBMIT", ""),
        ("LEARNER_FEE", ""),
        ("VERIFICATION", "licence_verification_officer"),
        ("ISSUE", ""),
        ("EXAM", "dl_examiner"),
    ],
)

_OLD_CHAINS: dict[str, tuple] = {
    ApplicationType.MANUFACTURER_LICENCE: _OLD_MANUFACTURER_CHAINS,
    ApplicationType.MODEL_APPROVAL: _OLD_MODEL_CHAINS,
    ApplicationType.DRIVING_LICENCE: _OLD_DRIVING_CHAINS,
    # X7.1: the generic X3.2 licence chain (an officer decided; X7.1 replaced it with the
    # verification and the site visit)
    ApplicationType.GARAGE_LICENCE: (
        [
            ("SUBMIT", ""),
            ("VERIFICATION", "verification_officer"),
            ("DECISION", "cro"),
            ("LICENCE_FEE", ""),
            ("ISSUE", ""),
        ],
        # X7.1: the verification and the site visit (the licences themselves were X7.2's business)
        [
            ("SUBMIT", ""),
            ("VERIFICATION", "licence_verification_officer"),
            ("SITE_VISIT", "garage_inspector"),
        ],
    ),
}


def _is_old_chain(policy: ApprovalPolicy) -> bool:
    """A chain seeded by an earlier sub-phase and never edited. It is replaced (as a new version);
    an administrator's own chain is left alone."""
    steps = list(policy.steps.select_related("role").order_by("step_no"))
    shape = [(s.code, s.role.code if s.role else "") for s in steps]
    # an edit in place stamps ``updated_by``
    return policy.updated_by_id is None and shape in _OLD_CHAINS.get(policy.application_type, ())


def seed_licence_policies(stdout: Any = None) -> int:
    """One all-zones chain per licence type, made only when the type has no active all-zones
    policy (an administrator's edited chain is never replaced). Returns how many were made."""
    made = 0
    for app_type, name_bn, name_en, fee in LICENCE_CHAINS:
        current = ApprovalPolicy.objects.filter(
            application_type=app_type, op_zone__isnull=True, is_active=True
        ).first()
        replace = current is not None and _is_old_chain(current)
        if current is not None and not replace:
            continue
        steps = _licence_chain(app_type, fee)
        made += int(_seed_chain(app_type, name_bn, name_en, steps, stdout, replace=replace))
    return made


def deactivate_retired_policies(stdout: Any = None) -> int:
    """X6.3: the policies of the retired types are closed, not deleted (ADR-X54). The applications
    that are already on the way keep their steps; no new work can start on them."""
    closed = 0
    for app_type in RETIRED_TYPES:
        live = ApprovalPolicy.objects.filter(
            application_type=app_type, op_zone__isnull=True, is_active=True
        )
        closed += live.update(is_active=False, updated_at=timezone.now())
    return closed


class Command(BaseCommand):
    help = "Seed the default approval policies (safe to run again)."

    def handle(self, *args: Any, **options: Any) -> None:
        created = int(seed_new_registration(self.stderr))
        created += int(seed_regularise(self.stderr))
        created += int(seed_fitness_renewal(self.stderr))
        for app_type, (name_bn, name_en, steps) in DEFAULTS.items():
            if app_type in (ApplicationType.NEW, ApplicationType.FITNESS_RENEWAL):
                continue  # the stage chains above
            if app_type in RETIRED_TYPES:
                continue  # X6.3: the retired types keep their policy, inactive (ADR-X54)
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
        created += seed_licence_policies(self.stderr)
        closed = deactivate_retired_policies(self.stderr)
        if closed:
            self.stdout.write(f"seed_policies: {closed} retired policies closed")
        self.stdout.write(f"seed_policies: {created} created")
