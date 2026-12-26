from django.db import models
from django.utils.translation import gettext_lazy as _


class TariffStatus(models.TextChoices):
    DRAFT = "DRAFT", _("Draft")
    APPROVED = "APPROVED", _("Approved")
    RETIRED = "RETIRED", _("Retired")


class Language(models.TextChoices):
    BN = "bn", _("Bangla")
    EN = "en", _("English")


class Platform(models.TextChoices):
    ANDROID = "ANDROID", _("Android")
    IOS = "IOS", _("iOS")


class AccountStatus(models.TextChoices):
    ACTIVE = "ACTIVE", _("Active")
    BLOCKED = "BLOCKED", _("Blocked")
    DELETED = "DELETED", _("Deleted")


class DriverStatus(models.TextChoices):
    PENDING = "PENDING", _("Waiting")
    APPROVED = "APPROVED", _("Approved")
    SUSPENDED = "SUSPENDED", _("Suspended")
    REFUSED = "REFUSED", _("Refused")
    CLOSED = "CLOSED", _("Closed")  # the account was deleted


class ConsentMethod(models.TextChoices):
    OWNER_OTP = "OWNER_OTP", _("Code from the owner")
    OWNER_SELF = "OWNER_SELF", _("The driver is the owner")
    REGISTERED_DRIVER = "REGISTERED_DRIVER", _("Registered driver")
    OFFICER = "OFFICER", _("Officer")
