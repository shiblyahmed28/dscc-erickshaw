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
    FILED = "FILED", _("Filed")
    SETTLED = "SETTLED", _("Settled")
    FORWARDED_TO_COURT = "FORWARDED_TO_COURT", _("Forwarded to court")
    WITHDRAWN = "WITHDRAWN", _("Withdrawn")


CLOSED_CASE_STATUSES = (CaseStatus.SETTLED, CaseStatus.FORWARDED_TO_COURT, CaseStatus.WITHDRAWN)
CLOSED_ACCIDENT_STATUSES = (
    AccidentStatus.SETTLED,
    AccidentStatus.FORWARDED_TO_COURT,
    AccidentStatus.WITHDRAWN,
)
