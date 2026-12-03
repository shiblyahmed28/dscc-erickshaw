"""Shared helpers of the fitness tests (W6.2): the Police settings the older tests rely on, and
completing an inspection with the inspector's three ticks."""

from typing import Any

from apps.compliance import serials, services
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


def all_parts_match(inspection: Any) -> dict[str, bool]:
    """X5.4: the answer "matches" for every recorded part number."""
    return {row["key"]: True for row in serials.checks(inspection)}


def complete(*, actor: Any, inspection: Any) -> Any:
    """Tick documents, NID and chassis, answer the part numbers (X5.4), then complete (an
    application's inspection needs them)."""
    services.record_verification(
        actor=actor,
        inspection=inspection,
        verification={"documents": True, "nid": True, "chassis": True},
        serial_matches=all_parts_match(inspection),
    )
    return services.complete_inspection(actor=actor, inspection=inspection)


def form4_items(*extra: dict[str, Any]) -> list[dict[str, Any]]:
    """The five Schedule IV items (a checklist version must keep them) plus ``extra`` ones."""
    five = [
        ("BRAKES", "ব্রেক ব্যবস্থা", "Brake system"),
        ("LIGHTS", "বাতি ব্যবস্থা", "Lighting system"),
        ("HORN", "হর্ন", "Horn"),
        ("SPEED_CONTROLLER", "গতি নিয়ন্ত্রক", "Speed controller"),
        ("CHASSIS_BODY", "চেসিস ও বডি", "Chassis and body condition"),
    ]
    return [{"code": c, "name_bn": bn, "name_en": en} for c, bn, en in five] + list(extra)
