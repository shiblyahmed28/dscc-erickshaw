"""The minutes of a decided committee round (X3.4): city identity, the committee, the
application, who sat and how each voted with their remarks, the decision, the attached papers and
the chair's signature block. It prints what was stored at the decision, never today's seats."""

import logging
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.core import audit, pdf
from apps.core.bangla_calendar import format_gregorian_bn
from apps.core.enums import AuditAction
from apps.core.i18n import bn_digits

from .enums import CommitteeRole, RoundPurpose, RoundStatus, VoteChoice
from .models import CommitteeRound

logger = logging.getLogger(__name__)
TEMPLATE = "pdf/committee_minutes.html"

CHOICES: dict[str, tuple[str, str]] = {
    VoteChoice.APPROVE: ("অনুমোদন", "Approve"),
    VoteChoice.REJECT: ("প্রত্যাখ্যান", "Reject"),
    VoteChoice.RETURN: ("ফেরত", "Return"),
}
ROLES: dict[str, tuple[str, str]] = {
    CommitteeRole.CHAIR: ("সভাপতি", "Chair"),
    CommitteeRole.SECRETARY: ("সদস্য সচিব", "Member-secretary"),
    CommitteeRole.MEMBER: ("সদস্য", "Member"),
}
PURPOSES: dict[str, tuple[str, str]] = {
    RoundPurpose.DOCUMENTS: ("নথি পর্যালোচনা", "Document review"),
    RoundPurpose.POST_VISIT: ("পরিদর্শন-পরবর্তী পর্যালোচনা", "Review after the factory visit"),
    RoundPurpose.MODEL: ("মডেল অনুমোদন পর্যালোচনা", "Model approval review"),
}


def context(round_: CommitteeRound) -> dict[str, Any]:
    summary = round_.summary or {}
    members = []
    for row in summary.get("list", []):
        choice = CHOICES.get(row.get("choice", ""))
        role = ROLES.get(row.get("role", ""), ("আর সদস্য নন", "No longer a member"))
        members.append(
            {
                "name_bn": row["name"]["bn"],
                "name_en": row["name"]["en"],
                "designation": row.get("designation", ""),
                "organisation_bn": (row.get("organisation") or {}).get("bn", ""),
                "role_bn": role[0],
                "role_en": role[1],
                "choice_bn": choice[0] if choice else "ভোট দেননি",
                "choice_en": choice[1] if choice else "Did not vote",
                "remarks": row.get("remarks", ""),
                "counted": row.get("counted", True),
            }
        )
    app = round_.application
    person = app.applicant_person
    decided = timezone.localtime(round_.decided_at) if round_.decided_at else None
    decision = CHOICES.get(round_.decision, ("", ""))
    purpose = PURPOSES[round_.purpose]
    chair = round_.decided_by
    return {
        "committee_bn": round_.committee.name_bn if round_.committee else "",
        "committee_en": round_.committee.name_en if round_.committee else "",
        "purpose_bn": purpose[0],
        "purpose_en": purpose[1],
        "number": bn_digits(round_.number),
        "application_no": app.application_no,
        "applicant_bn": person.name_bn if person else "",
        "applicant_en": person.name_en if person else "",
        "decided_on_bn": format_gregorian_bn(decided.date()) if decided else "",
        "decided_on_en": decided.strftime("%d %B %Y %H:%M") if decided else "",
        "members": members,
        "voted": bn_digits(summary.get("voted", 0)),
        "total": bn_digits(summary.get("members", 0)),
        "needed": bn_digits(summary.get("needed", 0)),
        "percent": bn_digits(summary.get("percent", 0)),
        "decision_bn": decision[0],
        "decision_en": decision[1],
        "decision_remarks": round_.decision_remarks,
        "quota_bn": bn_digits(round_.quota) if round_.quota else "",
        "quota_en": str(round_.quota or ""),
        "attachments": [a.file.original_name for a in round_.attachments.select_related("file")],
        "chair": (chair.full_name_bn or chair.full_name_en or chair.email) if chair else "",
        "chair_designation": (chair.designation_bn or chair.designation_en) if chair else "",
    }


@transaction.atomic
def make_minutes(*, round_id: Any, actor: Any) -> Any:
    """Render and store the minutes of a decided or closed round; None when there is none yet."""
    round_ = (
        CommitteeRound.objects.select_for_update(of=("self",))
        .select_related("committee", "application__applicant_person", "decided_by")
        .filter(pk=round_id, status__in=(RoundStatus.DECIDED, RoundStatus.CLOSED))
        .first()
    )
    if round_ is None:
        return None
    file = pdf.render(
        TEMPLATE,
        context(round_),
        actor=actor,
        name=f"minutes_{round_.application.application_no}_{round_.number}.pdf",
        app="licensing",
    )
    round_.minutes_file = file
    round_.save(update_fields=["minutes_file", "updated_at"])
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="licensing.committee_round",
        entity_id=round_.pk,
        after={"minutes_file": str(file.pk)},
    )
    return file
