"""Vehicles and registrations: manufacturers, models, ownership, registrations, QR, Blue Book,
driver assignments.
"""

from celery import shared_task


@shared_task(name="fleet.expire_licences")
def expire_licences() -> int:
    """Hourly (idempotent): suspend manufacturers whose licence ended and tell them (W4.1)."""
    from . import manufacturers

    return manufacturers.expire_licences()
