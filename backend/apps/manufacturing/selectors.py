"""Reads of the manufacturer module (X5.1)."""

from datetime import date
from typing import Any

from django.db.models import QuerySet
from django.utils import timezone

from apps.core.permissions import user_has_permission

from .models import Speedometer

PAGE = "page.speedometers"


def speedometers() -> QuerySet[Speedometer]:
    return Speedometer.objects.select_related("certificate").all()


def listed_speedometers(on: date | None = None) -> QuerySet[Speedometer]:
    """The ones an application may pick: active, approved by now and not past their last valid
    day."""
    day = on or timezone.localdate()
    return Speedometer.objects.filter(
        is_active=True, buet_approved_on__lte=day, valid_until__gte=day
    )


def may_read_certificate(user: Any, file: Any) -> bool:
    """A speedometer certificate: whoever may open the speedometer list."""
    return user_has_permission(user, PAGE) and Speedometer.objects.filter(certificate=file).exists()
