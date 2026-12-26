"""The people of DSCC Ride (RD1.2, ADR-RD-01): accounts, devices, sessions, emergency contacts,
drivers and the vehicles they may drive."""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import BaseModel

from .enums import AccountStatus, ConsentMethod, DriverStatus, Language, Platform


class RideAccount(BaseModel):
    """One mobile number in the app. It never opens a portal. ``person`` is set only when the
    person proved it: a driver by the code sent to the mobile of their licence."""

    mobile = models.CharField(max_length=20, unique=True, null=True, blank=True)
    name = models.CharField(max_length=150, blank=True)
    email = models.EmailField(max_length=254, blank=True)
    language = models.CharField(max_length=2, choices=Language.choices, default=Language.BN)
    person = models.ForeignKey(
        "person.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    status = models.CharField(
        max_length=8, choices=AccountStatus.choices, default=AccountStatus.ACTIVE
    )
    status_reason = models.CharField(max_length=300, blank=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(status="DELETED") | Q(mobile__isnull=False),
                name="ride_account_has_mobile",
            ),
        ]

    def __str__(self) -> str:
        return str(self.pk)


class RideDevice(BaseModel):
    account = models.ForeignKey(RideAccount, on_delete=models.CASCADE, related_name="devices")
    device_id = models.CharField(max_length=64)
    platform = models.CharField(max_length=7, choices=Platform.choices)
    push_token = models.CharField(max_length=400, blank=True)
    last_seen_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["account", "device_id"], name="ride_device_unique"),
        ]

    def __str__(self) -> str:
        return str(self.pk)


class RideRefreshToken(BaseModel):
    """A session of one device. Only the hash is kept. Every use gives a new token of the same
    ``family``; an old one used again ends the whole family."""

    device = models.ForeignKey(RideDevice, on_delete=models.CASCADE, related_name="tokens")
    family = models.UUIDField(db_index=True)
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    rotated_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return str(self.pk)


class EmergencyContact(BaseModel):
    account = models.ForeignKey(RideAccount, on_delete=models.CASCADE, related_name="contacts")
    name = models.CharField(max_length=150)
    mobile = models.CharField(max_length=20)

    class Meta:
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(fields=["account", "mobile"], name="ride_contact_unique"),
        ]

    def __str__(self) -> str:
        return str(self.pk)


class RideDriver(BaseModel):
    """The driver side of an account: the DSCC driving licence, proved by a code to its mobile."""

    account = models.OneToOneField(RideAccount, on_delete=models.PROTECT, related_name="driver")
    licence = models.ForeignKey(
        "licensing.Licence", on_delete=models.PROTECT, related_name="ride_drivers"
    )
    status = models.CharField(
        max_length=9, choices=DriverStatus.choices, default=DriverStatus.PENDING
    )
    reason = models.CharField(max_length=300, blank=True)
    # the state when the account was deleted: a suspension comes back with the person
    closed_as = models.CharField(max_length=9, choices=DriverStatus.choices, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # one person drives under one account (a deleted account lets the licence go)
            models.UniqueConstraint(
                fields=["licence"],
                condition=~Q(status="CLOSED"),
                name="ride_driver_one_per_licence",
            ),
        ]

    def __str__(self) -> str:
        return str(self.pk)


class DriverVehicleLink(BaseModel):
    """The owner's consent that this driver drives this e-rickshaw. Closed, never deleted."""

    driver = models.ForeignKey(RideDriver, on_delete=models.PROTECT, related_name="links")
    vehicle = models.ForeignKey(
        "fleet.Vehicle", on_delete=models.PROTECT, related_name="ride_links"
    )
    # who owned the vehicle at the consent: a new owner has not agreed to anything
    owner_person = models.ForeignKey("person.Person", on_delete=models.PROTECT, related_name="+")
    method = models.CharField(max_length=17, choices=ConsentMethod.choices)
    valid_until = models.DateField(null=True, blank=True)  # empty = until revoked
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    revoke_reason = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["driver", "vehicle"],
                condition=Q(revoked_at__isnull=True),
                name="ride_link_one_open",
            ),
        ]

    def __str__(self) -> str:
        return str(self.pk)
