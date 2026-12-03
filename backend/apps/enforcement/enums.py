from django.db import models
from django.utils.translation import gettext_lazy as _


class CaseStatus(models.TextChoices):
    FILED = "FILED", _("Filed")
    SETTLED = "SETTLED", _("Settled")
    FORWARDED_TO_COURT = "FORWARDED_TO_COURT", _("Forwarded to court")
    WITHDRAWN = "WITHDRAWN", _("Withdrawn")


class SubjectType(models.TextChoices):
    VEHICLE = "VEHICLE", _("Vehicle")
    DRIVER = "DRIVER", _("Driver")
    OWNER = "OWNER", _("Owner")
    DRIVING_LICENCE = "DRIVING_LICENCE", _("Driving licence")  # X4.1: the holder pays


class PayerRole(models.TextChoices):
    """In what capacity the person who pays the fine is charged (X4.1)."""

    OWNER = "OWNER", _("Owner")
    DRIVER = "DRIVER", _("Driver")


class AccidentStatus(models.TextChoices):
    """X4.2: REPORTED → UNDER_INVESTIGATION → CLOSED or FORWARDED (to court)."""

    REPORTED = "REPORTED", _("Reported")
    UNDER_INVESTIGATION = "UNDER_INVESTIGATION", _("Under investigation")
    CLOSED = "CLOSED", _("Closed")
    FORWARDED = "FORWARDED", _("Forwarded to court")


# the only moves an accident record may make
ACCIDENT_MOVES: dict[str, tuple[str, ...]] = {
    AccidentStatus.REPORTED: (AccidentStatus.UNDER_INVESTIGATION,),
    AccidentStatus.UNDER_INVESTIGATION: (AccidentStatus.CLOSED, AccidentStatus.FORWARDED),
}


class PersonRole(models.TextChoices):
    """What somebody was in an accident (X4.2)."""

    DRIVER = "DRIVER", _("Driver")
    PASSENGER = "PASSENGER", _("Passenger")
    PEDESTRIAN = "PEDESTRIAN", _("Pedestrian")
    OTHER = "OTHER", _("Other")


class Injury(models.TextChoices):
    NONE = "NONE", _("Not injured")
    MINOR = "MINOR", _("Minor injury")
    SERIOUS = "SERIOUS", _("Serious injury")
    DEATH = "DEATH", _("Death")


CLOSED_CASE_STATUSES = (CaseStatus.SETTLED, CaseStatus.FORWARDED_TO_COURT, CaseStatus.WITHDRAWN)
CLOSED_ACCIDENT_STATUSES = (AccidentStatus.CLOSED, AccidentStatus.FORWARDED)
