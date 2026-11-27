"""Police (W6.1): divisions and their ward map, inspection places and slots, bookings."""

from django.contrib.postgres.fields import ArrayField
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from apps.core.models import BaseModel, MasterModel

from .enums import OPEN_STATUSES, BookingStatus


class PoliceDivision(MasterModel):
    code = models.CharField(max_length=20, unique=True)
    name_bn = models.CharField(max_length=100)
    name_en = models.CharField(max_length=100)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "code"]

    def __str__(self) -> str:
        return self.name_en


class PoliceDivisionWard(BaseModel):
    """Which division a ward belongs to (a ward has exactly one). Seeded rows are best-judgement
    guesses from the geography and stay ``needs_review`` until the police confirm them."""

    division = models.ForeignKey(PoliceDivision, on_delete=models.PROTECT, related_name="wards")
    ward = models.OneToOneField(
        "geo.Ward", on_delete=models.PROTECT, related_name="police_division_link"
    )
    needs_review = models.BooleanField(default=True)

    class Meta:
        ordering = ["ward__number"]


class InspectionPlace(MasterModel):
    division = models.ForeignKey(PoliceDivision, on_delete=models.PROTECT, related_name="places")
    name_bn = models.CharField(max_length=150)
    name_en = models.CharField(max_length=150)
    address_bn = models.CharField(max_length=255, blank=True)
    address_en = models.CharField(max_length=255, blank=True)
    # W6.3: where the place is, for the police map (empty until the police enter it)
    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-90), MaxValueValidator(90)],
    )
    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True,
        validators=[MinValueValidator(-180), MaxValueValidator(180)],
    )

    class Meta:
        ordering = ["division__sort_order", "name_en"]


class InspectionSlot(BaseModel):
    """A published time the police can inspect: ``capacity`` vehicles at once."""

    place = models.ForeignKey(InspectionPlace, on_delete=models.PROTECT, related_name="slots")
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    capacity = models.PositiveSmallIntegerField(default=1)
    is_open = models.BooleanField(default=True)

    class Meta:
        ordering = ["date", "start_time"]
        constraints = [
            models.UniqueConstraint(
                fields=["place", "date", "start_time"], name="police_slot_unique_time"
            ),
            models.CheckConstraint(condition=Q(capacity__gte=1), name="police_slot_capacity_pos"),
            models.CheckConstraint(
                condition=Q(end_time__gt=models.F("start_time")), name="police_slot_time_order"
            ),
        ]


class InspectionBooking(BaseModel):
    application = models.ForeignKey(
        "workflow.Application", on_delete=models.PROTECT, related_name="inspection_bookings"
    )
    division = models.ForeignKey(PoliceDivision, on_delete=models.PROTECT, related_name="bookings")
    status = models.CharField(
        max_length=12, choices=BookingStatus.choices, default=BookingStatus.REQUESTED
    )
    # what the citizen asked for: a published slot (``slot`` below, held at once) or up to three
    # dates the police choose from
    proposed_dates = ArrayField(models.DateField(), default=list, blank=True)
    note = models.CharField(max_length=300, blank=True)
    # the slot held or confirmed, and the time the police fixed
    slot = models.ForeignKey(
        InspectionSlot, null=True, blank=True, on_delete=models.PROTECT, related_name="bookings"
    )
    place = models.ForeignKey(
        InspectionPlace, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    scheduled_on = models.DateField(null=True, blank=True)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    confirmed_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    confirmed_at = models.DateTimeField(null=True, blank=True)
    assigned_to = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    reschedule_count = models.PositiveSmallIntegerField(default=0)
    reason = models.CharField(max_length=300, blank=True)
    reminder_day_sent = models.BooleanField(default=False)
    reminder_hours_sent = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["application"],
                condition=Q(status__in=[s.value for s in OPEN_STATUSES]),
                name="police_booking_one_open",
            ),
        ]
        indexes = [models.Index(fields=["division", "status"], name="police_booking_div_status")]
