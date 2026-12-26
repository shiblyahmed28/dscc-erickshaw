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


class OfficeType(models.TextChoices):
    HQ = "HQ", _("Headquarters")
    ZONAL = "ZONAL", _("Zonal office")
    WARD = "WARD", _("Ward office")
    COUNTER = "COUNTER", _("Service counter")
    INSPECTION = "INSPECTION", _("Inspection centre")


class PermissionKind(models.TextChoices):
    PAGE = "PAGE", _("Page")
    ACTION = "ACTION", _("Action")
    FIELD = "FIELD", _("Field")
    REPORT = "REPORT", _("Report")


class ScopeType(models.TextChoices):
    ALL = "ALL", _("All of the organisation")
    OP_ZONE = "OP_ZONE", _("Operating zones")
    WARD = "WARD", _("Wards")
    OFFICE = "OFFICE", _("Offices")
    POLICE_DIVISION = "POLICE_DIVISION", _("Police divisions")  # ids exist from W6.1
    MANUFACTURER = "MANUFACTURER", _("Manufacturers")


class OrganisationKind(models.TextChoices):
    """Who an organisation is (REVISION_W §1). TREASURY is a payee only: it has no users."""

    DSCC = "DSCC", _("Dhaka South City Corporation")
    POLICE = "POLICE", _("Bangladesh Police (Traffic)")
    TREASURY = "TREASURY", _("Government treasury")
    MANUFACTURER = "MANUFACTURER", _("Manufacturer")
    # X3.4: people who sit on licence committees (LGD, BUET, District Administration …)
    COMMITTEE = "COMMITTEE", _("Committee")
    CITIZEN = "CITIZEN", _("Citizens")


class RoleKind(models.TextChoices):
    """Which organisation kind a role may be granted to. SYSTEM roles (super admin) are held by
    users of the system owner, DSCC."""

    DSCC = "DSCC", _("DSCC")
    POLICE = "POLICE", _("Police")
    MANUFACTURER = "MANUFACTURER", _("Manufacturer")
    COMMITTEE = "COMMITTEE", _("Committee")  # X3.4
    SYSTEM = "SYSTEM", _("System")


class OtpPurpose(models.TextChoices):
    SIGNUP = "SIGNUP", _("Sign-up")
    RESET = "RESET", _("Password reset")
    ADD_CONTACT = "ADD_CONTACT", _("Add a contact")
    SET_PASSWORD = "SET_PASSWORD", _("Set password link")
    HANDOVER = "HANDOVER", _("Document handover")
    # RD1.2: the ride app (sign-in, the driving licence, the owner's consent)
    RIDE_SIGNIN = "RIDE_SIGNIN", _("Ride app sign-in")
    RIDE_LICENCE = "RIDE_LICENCE", _("Ride app driving licence")
    RIDE_OWNER = "RIDE_OWNER", _("Ride app owner's consent")


class OtpChannel(models.TextChoices):
    EMAIL = "EMAIL", _("Email")
    SMS = "SMS", _("SMS")
