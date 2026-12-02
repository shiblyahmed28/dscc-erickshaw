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
