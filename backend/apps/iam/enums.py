"""Identity & access enums (values UPPER_SNAKE, DATABASE.md §12)."""

from django.db import models
from django.utils.translation import gettext_lazy as _


class UserType(models.TextChoices):
    STAFF = "STAFF", _("Staff")
    CITIZEN = "CITIZEN", _("Citizen")


class Language(models.TextChoices):
    BN = "BN", _("Bangla")
    EN = "EN", _("English")


class Theme(models.TextChoices):
    DSCC = "DSCC", _("DSCC")
    LIGHT = "LIGHT", _("Light")
    DARK = "DARK", _("Dark")
