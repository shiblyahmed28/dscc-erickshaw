"""Choices of the shared licence record (X3.1, REVISION_X §7)."""

from typing import Any

from django.db import models
from django.utils.translation import gettext_lazy as _


class LicenceKind(models.TextChoices):
    MANUFACTURER = "MANUFACTURER", _("Manufacturer licence")
    MODEL = "MODEL", _("Model approval")
    LEARNER = "LEARNER", _("Learner permit")
    DRIVING = "DRIVING", _("Driving licence")
    GARAGE = "GARAGE", _("Garage licence")
    CHARGING = "CHARGING", _("Charging point licence")


# kinds whose holder is an organisation (the manufacturer company); the others are held by a person
ORGANISATION_KINDS = (LicenceKind.MANUFACTURER, LicenceKind.MODEL)


class LicenceStatus(models.TextChoices):
    ACTIVE = "ACTIVE", _("Active")
    EXPIRED = "EXPIRED", _("Expired")
    SUSPENDED = "SUSPENDED", _("Suspended")
    CANCELLED = "CANCELLED", _("Cancelled")
    CLOSED = "CLOSED", _("Closed")


# a licence in one of these states still "holds" its subject (one per subject and kind)
HOLDING_STATUSES = (LicenceStatus.ACTIVE, LicenceStatus.SUSPENDED)
# end states: nothing moves a licence out of them
FINAL_STATUSES = (LicenceStatus.CANCELLED, LicenceStatus.CLOSED)


class LicenceEventType(models.TextChoices):
    ISSUED = "ISSUED", _("Issued")
    ADOPTED = "ADOPTED", _("Recorded from earlier data")
    RENEWED = "RENEWED", _("Validity changed")
    SUSPENDED = "SUSPENDED", _("Suspended")
    REINSTATED = "REINSTATED", _("Reinstated")
    CANCELLED = "CANCELLED", _("Cancelled")
    EXPIRED = "EXPIRED", _("Expired")
    CLOSED = "CLOSED", _("Closed")
    QUOTA_USED = "QUOTA_USED", _("Quota used")
    QUOTA_RAISED = "QUOTA_RAISED", _("Quota increased")
    QUOTA_FREED = "QUOTA_FREED", _("Quota given back")
    REMINDED = "REMINDED", _("Expiry reminder sent")
    PDF_MADE = "PDF_MADE", _("PDF made")


# ------------------------------------------------------------------ X3.3: appointments


class AppointmentPurpose(models.TextChoices):
    DL_EXAM = "DL_EXAM", _("Driving licence exam")
    SITE_VISIT = "SITE_VISIT", _("Site visit")
    FACTORY_VISIT = "FACTORY_VISIT", _("Factory visit")


class AppointmentStatus(models.TextChoices):
    SCHEDULED = "SCHEDULED", _("Scheduled")
    DONE = "DONE", _("Done")
    MISSED = "MISSED", _("Missed")
    CANCELLED = "CANCELLED", _("Cancelled")


class AppointmentAction(models.TextChoices):
    SCHEDULED = "SCHEDULED", _("Scheduled")
    RESCHEDULED = "RESCHEDULED", _("Rescheduled")
    CANCELLED = "CANCELLED", _("Cancelled")
    DONE = "DONE", _("Done")
    MISSED = "MISSED", _("Missed")


# an exam is held at an exam centre in a published slot; a visit may also take a free date
SLOT_ONLY_PURPOSES = (AppointmentPurpose.DL_EXAM,)


# ------------------------------------------------------------------ X3.3: scored checklists


class ChecklistKind(models.TextChoices):
    FACTORY = "FACTORY", _("Factory visit")
    MODEL_TEST = "MODEL_TEST", _("Model test")
    DL_EXAM = "DL_EXAM", _("Driving licence exam")
    GARAGE_SITE = "GARAGE_SITE", _("Garage site")
    CHARGING_SITE = "CHARGING_SITE", _("Charging point site")


class ChecklistItemType(models.TextChoices):
    YES_NO = "YES_NO", _("Yes or no")
    SCORE = "SCORE", _("Score")
    NUMBER = "NUMBER", _("Measured number")
    TEXT = "TEXT", _("Text")


class ChecklistRunStatus(models.TextChoices):
    DRAFT = "DRAFT", _("Draft")
    SIGNED = "SIGNED", _("Signed")


class ChecklistResult(models.TextChoices):
    PASS = "PASS", _("Pass")
    FAIL = "FAIL", _("Fail")


# which licence kind an application type is about, for renewals too (REVISION_X §8)
PURPOSES_OF_KIND: dict[str, tuple[str, ...]] = {
    LicenceKind.MANUFACTURER: (AppointmentPurpose.FACTORY_VISIT,),
    LicenceKind.MODEL: (AppointmentPurpose.FACTORY_VISIT,),
    LicenceKind.LEARNER: (AppointmentPurpose.DL_EXAM,),
    LicenceKind.DRIVING: (AppointmentPurpose.DL_EXAM,),
    LicenceKind.GARAGE: (AppointmentPurpose.SITE_VISIT,),
    LicenceKind.CHARGING: (AppointmentPurpose.SITE_VISIT,),
}
CHECKLISTS_OF_KIND: dict[str, tuple[str, ...]] = {
    LicenceKind.MANUFACTURER: (ChecklistKind.FACTORY, ChecklistKind.MODEL_TEST),
    LicenceKind.MODEL: (ChecklistKind.FACTORY, ChecklistKind.MODEL_TEST),
    LicenceKind.LEARNER: (ChecklistKind.DL_EXAM,),
    LicenceKind.DRIVING: (ChecklistKind.DL_EXAM,),
    # one application may ask for a garage and a charging point (REVISION_X §8.4)
    LicenceKind.GARAGE: (ChecklistKind.GARAGE_SITE, ChecklistKind.CHARGING_SITE),
    LicenceKind.CHARGING: (ChecklistKind.CHARGING_SITE,),
}


def is_open_for_work(app: Any) -> bool:
    """Whether a licence application may still be given an appointment or a score sheet.

    Every licence application is open while it is on its way. The driving chain is the one that
    is open in ``ISSUED`` as well: the learner permit is held and the driving exam is still to
    come (X6.2, ADR-X53).
    """
    from apps.workflow.enums import (
        LICENCE_IN_PROGRESS_STATES,
        ApplicationState,
        ApplicationType,
    )

    if app.state in LICENCE_IN_PROGRESS_STATES:
        return True
    return app.type == ApplicationType.DRIVING_LICENCE and app.state == ApplicationState.ISSUED


# ------------------------------------------------------------------ X3.4: committees


class CommitteePurpose(models.TextChoices):
    MANUFACTURER = "MANUFACTURER", _("Manufacturer licences")
    MODEL = "MODEL", _("Model approvals")


class CommitteeRole(models.TextChoices):
    CHAIR = "CHAIR", _("Chair")
    SECRETARY = "SECRETARY", _("Member-secretary")
    MEMBER = "MEMBER", _("Member")


# what a seat's role needs besides ``committee.vote``
PERMISSION_OF_SEAT: dict[str, str] = {
    CommitteeRole.CHAIR: "committee.decide",
    CommitteeRole.SECRETARY: "committee.secretary",
}


class RoundPurpose(models.TextChoices):
    DOCUMENTS = "DOCUMENTS", _("Documents")
    POST_VISIT = "POST_VISIT", _("After the factory visit")
    MODEL = "MODEL", _("Model approval")


# the workflow step codes of a COMMITTEE stage, and the round each opens
ROUND_OF_STEP: dict[str, str] = {
    "COMMITTEE_DOCUMENTS": RoundPurpose.DOCUMENTS,
    "COMMITTEE_POST_VISIT": RoundPurpose.POST_VISIT,
    "COMMITTEE_MODEL": RoundPurpose.MODEL,  # X5.3: the one round of a model approval
}


class RoundStatus(models.TextChoices):
    OPEN = "OPEN", _("Voting")
    DECIDED = "DECIDED", _("Decided")
    CLOSED = "CLOSED", _("Closed")
    CANCELLED = "CANCELLED", _("Cancelled")


class VoteChoice(models.TextChoices):
    APPROVE = "APPROVE", _("Approve")
    REJECT = "REJECT", _("Reject")
    RETURN = "RETURN", _("Return for more information")
