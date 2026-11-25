"""Keep ``notify_event`` equal to the events in the code (W2.2). Called by ``seed_templates`` (so
``make seed`` and the installer do it) and by the matrix API; safe to run again."""

from django.db import transaction

from . import catalogue
from .event_names import INTERNAL, NAMES
from .models import Event


def all_codes() -> list[str]:
    return sorted({*catalogue.codes(), *INTERNAL})


def missing_names() -> list[str]:
    return [c for c in all_codes() if c not in NAMES]


@transaction.atomic
def sync_events() -> int:
    """Create or refresh one row per event code; returns how many rows were created. Events that
    are no longer in the code are switched off, never deleted (history)."""
    made = 0
    live = set(all_codes())
    for code in sorted(live):
        bn, en = NAMES.get(code, (code, code))
        _, created = Event.objects.update_or_create(
            code=code,
            defaults={
                "module": code.split(".", 1)[0],
                "name_bn": bn,
                "name_en": en,
                "has_context": code not in INTERNAL,
                "is_active": True,
            },
        )
        made += int(created)
    Event.objects.exclude(code__in=live).update(is_active=False)
    return made
