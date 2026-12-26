from django.db import models
from django.utils.translation import gettext_lazy as _


class TariffStatus(models.TextChoices):
    DRAFT = "DRAFT", _("Draft")
    APPROVED = "APPROVED", _("Approved")
    RETIRED = "RETIRED", _("Retired")
