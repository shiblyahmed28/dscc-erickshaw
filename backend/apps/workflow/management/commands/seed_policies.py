"""Seed the default approval policies (docs/RBAC.md §5). Idempotent: an application type that
already has an active all-zones policy is left alone (edit it in Settings → Approval policies)."""

from typing import Any

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.iam.models import Role
from apps.workflow.enums import ApplicationType, StepMode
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


class Command(BaseCommand):
    help = "Seed the default approval policies (safe to run again)."

    def handle(self, *args: Any, **options: Any) -> None:
        created = 0
        for app_type, (name_bn, name_en, steps) in DEFAULTS.items():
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
        self.stdout.write(f"seed_policies: {created} created")
