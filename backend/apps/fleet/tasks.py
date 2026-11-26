"""Vehicles and registrations: manufacturers, models, ownership, registrations, QR, Blue Book,
driver assignments.
"""

from celery import shared_task


@shared_task(name="fleet.expire_licences")
def expire_licences() -> int:
    """Hourly (idempotent): warn before a licence ends; suspend those whose licence ended."""
    from . import manufacturers

    manufacturers.warn_expiring()  # 30 and 7 days before the end (once each)
    return manufacturers.expire_licences()
