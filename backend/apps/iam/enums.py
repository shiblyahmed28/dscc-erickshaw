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


class LoginResult(models.TextChoices):
    SUCCESS = "SUCCESS", _("Success")
    FAILURE = "FAILURE", _("Failure")
    LOCKED = "LOCKED", _("Locked")
    MFA_FAILED = "MFA_FAILED", _("MFA failed")


class LoginSource(models.TextChoices):
    KEYCLOAK_EVENT = "KEYCLOAK_EVENT", _("Keycloak event")
    API = "API", _("API")
