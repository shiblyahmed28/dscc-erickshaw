"""Timeline source of the person app (identity, profiles, documents, training, ID cards)."""

from datetime import datetime
from typing import Any

from apps.core import timeline
from apps.core.timeline import TimelineItem

from .models import DriverCard, Person, PersonDocument, TrainingRecord


def person_source(
    person_id: Any, *, user: Any, before: datetime | None, limit: int
) -> list[TimelineItem]:
    # the view has already checked the page permission; a person is city-wide master data
    person = Person.objects.select_related("owner_profile", "driver_profile").filter(pk=person_id)
    person_row = person.first()
    if person_row is None:
        return []
    owner = getattr(person_row, "owner_profile", None)
    driver = getattr(person_row, "driver_profile", None)
    return timeline.audit_items(
        [
            ("person.person", [person_row.pk]),
            ("person.owner_profile", [owner.pk] if owner else []),
            ("person.driver_profile", [driver.pk] if driver else []),
            (
                "person.document",
                PersonDocument.objects.filter(person=person_row).values_list("pk", flat=True),
            ),
            (
                "person.training_record",
                TrainingRecord.objects.filter(person=person_row).values_list("pk", flat=True),
            ),
            (
                "person.driver_card",
                DriverCard.objects.filter(driver_profile__person=person_row).values_list(
                    "pk", flat=True
                ),
            ),
        ],
        before=before,
        limit=limit,
        link=f"/persons/{person_row.pk}",
    )


def register() -> None:
    timeline.register_timeline_source("person", person_source)
