"""Workflow enums (values UPPER_SNAKE, DATABASE.md §9 and §12)."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class ApplicationType(models.TextChoices):
    NEW = "NEW", _("New registration")
    REGULARISE = "REGULARISE", _("Regularise an existing vehicle")
    TRANSFER = "TRANSFER", _("Ownership transfer")
    DUPLICATE_PLATE = "DUPLICATE_PLATE", _("Duplicate number plate")
    DUPLICATE_BLUE_BOOK = "DUPLICATE_BLUE_BOOK", _("Duplicate Blue Book")
    CANCEL = "CANCEL", _("Cancellation")
    DRIVER_CARD = "DRIVER_CARD", _("Driver card")
    GARAGE_LICENCE = "GARAGE_LICENCE", _("Garage licence")


class Channel(models.TextChoices):
    ONLINE = "ONLINE", _("Online")
    COUNTER = "COUNTER", _("Counter")


class ApplicationState(models.TextChoices):
    DRAFT = "DRAFT", _("Draft")
    AWAITING_PAYMENT = "AWAITING_PAYMENT", _("Awaiting payment")
    SUBMITTED = "SUBMITTED", _("Submitted")
    IN_REVIEW = "IN_REVIEW", _("In review")
    RETURNED = "RETURNED", _("Returned")
    APPROVED = "APPROVED", _("Approved")
    REJECTED = "REJECTED", _("Rejected")
    ISSUED = "ISSUED", _("Issued")
    APPEALED = "APPEALED", _("Appealed")
    WITHDRAWN = "WITHDRAWN", _("Withdrawn")


# states in which an application counts towards a person's limit and a zone's quota (§6)
OPEN_STATES = (ApplicationState.SUBMITTED, ApplicationState.IN_REVIEW, ApplicationState.APPROVED)
# states of an application that still counts against the applicant's NID limit (RETURNED is waiting
# for the applicant, it is not dead)
LIMIT_COUNTING_STATES = (*OPEN_STATES, ApplicationState.RETURNED)


class ChassisDecision(models.TextChoices):
    """What the approver decided for a manually entered chassis (R3.2)."""

    ADD_TO_MASTER = "ADD_TO_MASTER", _("Added to the chassis master")
    KEEP_MANUAL = "KEEP_MANUAL", _("Kept as a manual entry")


class Decision(models.TextChoices):
    APPROVED = "APPROVED", _("Approved")
    REJECTED = "REJECTED", _("Rejected")


class DocType(models.TextChoices):
    NID_COPY = "NID_COPY", _("NID copy")
    PHOTO = "PHOTO", _("Photo")
    FEE_RECEIPT = "FEE_RECEIPT", _("Fee receipt")
    FITNESS_CERT = "FITNESS_CERT", _("Fitness certificate")
    BUET_CLEARANCE = "BUET_CLEARANCE", _("BUET clearance")
    INSURANCE = "INSURANCE", _("Insurance")
    OWNERSHIP_PROOF = "OWNERSHIP_PROOF", _("Ownership proof")
    OTHER = "OTHER", _("Other")


class DocStatus(models.TextChoices):
    PENDING = "PENDING", _("Pending")
    VERIFIED = "VERIFIED", _("Verified")
    REJECTED = "REJECTED", _("Rejected")


class EventType(models.TextChoices):
    CREATED = "CREATED", _("Created")
    SUBMITTED = "SUBMITTED", _("Submitted")
    STEP_APPROVED = "STEP_APPROVED", _("Step approved")
    RETURNED = "RETURNED", _("Returned")
    CLARIFICATION_REQUESTED = "CLARIFICATION_REQUESTED", _("Clarification requested")
    CLARIFIED = "CLARIFIED", _("Clarified")
    ESCALATED = "ESCALATED", _("Escalated")
    APPROVED = "APPROVED", _("Approved")
    REJECTED = "REJECTED", _("Rejected")
    ISSUED = "ISSUED", _("Issued")
    APPEALED = "APPEALED", _("Appealed")
    APPEAL_DECIDED = "APPEAL_DECIDED", _("Appeal decided")
    WITHDRAWN = "WITHDRAWN", _("Withdrawn")
    COMMENT = "COMMENT", _("Comment")


class Flag(models.TextChoices):
    """Warnings attached to an application (never blocking here, except AGE_CHECK at submit)."""

    DUPLICATE_CHASSIS = "DUPLICATE_CHASSIS", _("Duplicate chassis number")
    DUPLICATE_MOTOR = "DUPLICATE_MOTOR", _("Duplicate motor number")
    OVER_NID_LIMIT = "OVER_NID_LIMIT", _("Over the per-NID limit")
    NID_UNVERIFIED = "NID_UNVERIFIED", _("NID not verified")
    NID_MISSING = "NID_MISSING", _("NID not recorded")
    AGE_CHECK = "AGE_CHECK", _("Owner below the minimum age")
    QUOTA_FULL = "QUOTA_FULL", _("Zone quota reached")
    MISSING_FITNESS = "MISSING_FITNESS", _("No fitness certificate yet")
    CITIZEN_LINK_UNVERIFIED = "CITIZEN_LINK_UNVERIFIED", _("Citizen link not verified")
    FEE_PENDING_DSCC = "FEE_PENDING_DSCC", _("Fee not decided by DSCC yet")
    CHASSIS_NOT_IN_MASTER = "CHASSIS_NOT_IN_MASTER", _("Chassis not in the DSCC chassis master")
    CHASSIS_UNAVAILABLE = "CHASSIS_UNAVAILABLE", _("Chassis taken after an appeal")


BLOCKING_FLAGS = (Flag.AGE_CHECK,)


class StepMode(models.TextChoices):
    ANY_ONE = "ANY_ONE", _("Any one approver")
    ALL = "ALL", _("Every eligible approver")
    MIN_N = "MIN_N", _("At least N approvers")


class StepStatus(models.TextChoices):
    PENDING = "PENDING", _("Waiting")
    ACTIVE = "ACTIVE", _("Open")
    DONE = "DONE", _("Done")
    CANCELLED = "CANCELLED", _("Cancelled")


class TaskStatus(models.TextChoices):
    PENDING = "PENDING", _("Pending")
    APPROVED = "APPROVED", _("Approved")
    REJECTED = "REJECTED", _("Rejected")
    RETURNED = "RETURNED", _("Returned")
    SKIPPED = "SKIPPED", _("Skipped")
    ESCALATED = "ESCALATED", _("Escalated")
    CANCELLED = "CANCELLED", _("Cancelled")


OPEN_TASK_STATUSES = (TaskStatus.PENDING, TaskStatus.ESCALATED)


class SlaState(models.TextChoices):
    GREEN = "GREEN", _("On time")
    AMBER = "AMBER", _("Due soon")
    RED = "RED", _("Overdue")


class AppealSubject(models.TextChoices):
    APPLICATION = "APPLICATION", _("Application")
    CASE = "CASE", _("Enforcement case")  # P6.2


class AppealDecision(models.TextChoices):
    UPHELD = "UPHELD", _("Rejection upheld")
    OVERTURNED = "OVERTURNED", _("Rejection overturned")
