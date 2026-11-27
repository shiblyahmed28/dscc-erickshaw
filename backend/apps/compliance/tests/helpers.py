"""Shared helpers of the fitness tests (W6.2): the Police settings the older tests rely on, and
completing an inspection with the inspector's three ticks."""

from typing import Any

from apps.compliance import services
from apps.core import settings_registry, settings_store


def police_setting(key: str, value: Any) -> None:
    definition = settings_registry.get_def(key)
    assert definition is not None
    settings_store.save_current(key, value, group=definition.group)


def open_police_rules() -> None:
    """The permissive Police settings the first fitness tests were written for: the inspector may
    countersign, and a failed vehicle may be re-inspected (both are off by default now)."""
    police_setting("COUNTERSIGN_SAME_OFFICER_ALLOWED", True)
    police_setting("REINSPECTION_ALLOWED", True)
    police_setting("REINSPECTION_MAX", 5)


def complete(*, actor: Any, inspection: Any) -> Any:
    """Tick documents, NID and chassis, then complete (an application's inspection needs them)."""
    services.record_verification(
        actor=actor,
        inspection=inspection,
        verification={"documents": True, "nid": True, "chassis": True},
    )
    return services.complete_inspection(actor=actor, inspection=inspection)
