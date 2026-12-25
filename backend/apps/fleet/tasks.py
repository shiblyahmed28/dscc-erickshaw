"""Vehicles and registrations: manufacturers, models, ownership, registrations, QR, Blue Book,
driver assignments.
"""

from celery import shared_task


@shared_task(name="fleet.expire_licences")
def expire_licences() -> int:
    """Hourly (idempotent): suspend the manufacturers whose licence ended. The reminders before
    the end and the notice at the end are the licence job's (``licensing.daily``, X3.1)."""
    from . import manufacturers

    return manufacturers.expire_licences()


@shared_task(name="fleet.refresh_blue_book")
def refresh_blue_book(registration_id: str, current_use: bool = False) -> None:
    from . import bluebook_events

    bluebook_events.refresh(registration_id, current_use=current_use)


@shared_task(name="fleet.announce_chassis_switches")
def announce_chassis_switches() -> list[str]:
    """00:10 Asia/Dhaka: tell the officers about a chassis switch whose new value starts today."""
    from . import chassis_policy

    return chassis_policy.announce_started()
