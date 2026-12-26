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


class TripState(models.TextChoices):
    """Spec §5.1. ``QUOTED`` is the quote itself: a trip begins when it is asked for."""

    SCHEDULED = "SCHEDULED", _("Booked")
    REQUESTED = "REQUESTED", _("Asked for")
    SEARCHING = "SEARCHING", _("Looking for a driver")
    ACCEPTED = "ACCEPTED", _("A driver accepted")
    ARRIVING = "ARRIVING", _("The driver is coming")
    ARRIVED = "ARRIVED", _("The driver is there")
    ON_TRIP = "ON_TRIP", _("On the way")
    COMPLETED = "COMPLETED", _("Completed")
    NO_DRIVER = "NO_DRIVER", _("No driver found")
    CANCELLED_RIDER = "CANCELLED_RIDER", _("Cancelled by the rider")
    CANCELLED_DRIVER = "CANCELLED_DRIVER", _("Cancelled by the driver")
    CANCELLED_DSCC = "CANCELLED_DSCC", _("Cancelled by the office")


class TripBy(models.TextChoices):
    RIDER = "RIDER", _("Rider")
    DRIVER = "DRIVER", _("Driver")
    OFFICE = "OFFICE", _("Office")
    SYSTEM = "SYSTEM", _("System")


class OfferAnswer(models.TextChoices):
    OPEN = "OPEN", _("Open")
    ACCEPTED = "ACCEPTED", _("Accepted")
    DECLINED = "DECLINED", _("Declined")
    EXPIRED = "EXPIRED", _("Expired")
    TAKEN = "TAKEN", _("Taken by another driver")


class PaymentMethod(models.TextChoices):
    CASH = "CASH", _("Cash")
