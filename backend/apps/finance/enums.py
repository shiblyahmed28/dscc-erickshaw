"""Finance enums (values UPPER_SNAKE, DATABASE.md §12)."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class FeeCode(models.TextChoices):
    """Fixed fee codes (BUSINESS_RULES.md §3); adding one needs a developer and a migration."""

    FORM = "FORM", _("Application form")
    REG_2P = "REG_2P", _("Registration, 2 passengers")
    REG_4P = "REG_4P", _("Registration, 4 passengers")
    RENEW_2P = "RENEW_2P", _("Renewal, 2 passengers")
    RENEW_4P = "RENEW_4P", _("Renewal, 4 passengers")
    FITNESS = "FITNESS", _("Fitness inspection")
    DUP_PLATE = "DUP_PLATE", _("Duplicate plate")
    DUP_BLUE_BOOK = "DUP_BLUE_BOOK", _("Duplicate Blue Book")
    TRANSFER = "TRANSFER", _("Ownership transfer")
    LATE_RENEWAL = "LATE_RENEWAL", _("Late renewal")


# passenger capacity a capacity-specific fee code applies to
CAPACITY_OF: dict[str, int] = {
    FeeCode.REG_2P: 2,
    FeeCode.REG_4P: 4,
    FeeCode.RENEW_2P: 2,
    FeeCode.RENEW_4P: 4,
}
CAPACITIES = (2, 4)
