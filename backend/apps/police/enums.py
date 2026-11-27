from django.db import models
from django.utils.translation import gettext_lazy as _


class BookingStatus(models.TextChoices):
    REQUESTED = "REQUESTED", _("Waiting for police")
    CONFIRMED = "CONFIRMED", _("Confirmed")
    CANCELLED = "CANCELLED", _("Cancelled")
    NO_SHOW = "NO_SHOW", _("Did not come")
    DONE = "DONE", _("Inspected")


OPEN_STATUSES = (BookingStatus.REQUESTED, BookingStatus.CONFIRMED)


class BookingMode(models.TextChoices):
    SLOTS_OR_PROPOSE = "SLOTS_OR_PROPOSE", _("Slots or proposed dates")
    SLOTS_ONLY = "SLOTS_ONLY", _("Slots only")
    PROPOSE_ONLY = "PROPOSE_ONLY", _("Proposed dates only")


class TaskAssignment(models.TextChoices):
    SHARED_QUEUE = "SHARED_QUEUE", _("Shared queue")
    LEAST_BUSY = "LEAST_BUSY", _("Least busy officer")


MAX_PROPOSED_DATES = 3
