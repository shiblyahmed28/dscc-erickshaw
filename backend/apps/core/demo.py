"""TEMPORARY aid for demonstrations and manual testing (ADR-X93; TODO.md "Remove or switch off
before go-live"). Inspection and visit dates are normally checked against the clock, so a whole
workflow cannot be shown in one sitting. Never in effect with the production settings."""

from django.conf import settings

from . import settings_store

SETTING = "DEMO_ANY_INSPECTION_DATE"


def any_inspection_date() -> bool:
    """True: book today or a past time, and finish a visit before its day."""
    return bool(settings.DEMO_DATES_POSSIBLE and settings_store.get_value(SETTING))
