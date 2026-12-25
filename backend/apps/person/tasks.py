"""Person registry: persons (NID protected), owner and driver profiles, documents, training."""

from celery import shared_task

from integrations.intercc import HubUnavailable


@shared_task(
    bind=True,
    name="person.report_nid_counts",
    max_retries=8,
    autoretry_for=(HubUnavailable,),
    retry_backoff=60,
    retry_backoff_max=3600,
)
def report_nid_counts(self, person_id: str) -> dict[str, int]:
    """X2.6: send this city's per-kind counts of one person to the national hub. Idempotent (the
    hub keeps the latest count per city, hash and kind); retried with backoff while the hub is
    down. Takes an id, never a NID."""
    from . import nid_limits
    from .models import Person

    person = Person.objects.filter(pk=person_id).first()
    if person is None or not person.has_nid:
        return {}
    return nid_limits.report_now(person)


@shared_task(name="person.hub_resync")
def hub_resync() -> dict[str, int]:
    """Every night: send all per-NID counts again, so the hub never keeps an old one. Nothing to do
    while the hub is off."""
    from django.conf import settings

    from . import nid_limits

    if not settings.HUB_ENABLED:
        return {"sent": 0, "failed": 0}
    sent, failed = nid_limits.resync()
    return {"sent": sent, "failed": failed}
