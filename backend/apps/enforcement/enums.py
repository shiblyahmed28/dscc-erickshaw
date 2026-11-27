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


CLOSED_CASE_STATUSES = (CaseStatus.SETTLED, CaseStatus.FORWARDED_TO_COURT, CaseStatus.WITHDRAWN)
