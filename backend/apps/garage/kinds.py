"""Which licences, checklists and fees a garage application asks for (X7.2).

One garage application covers a garage **and/or** a charging point (REVISION_X §8.4). The
workflow engine assumes one licence kind per application, so the module says which kinds **this**
application is about — the ticks in the ``request`` section decide.

The same ticks decide the checklist kinds the inspector fills and the fee lines the licence
invoice carries:

============  ==================  ==================  =====================
tick          licence kind        checklist kind      fee line
============  ==================  ==================  =====================
garage        ``GARAGE``          ``GARAGE_SITE``     ``GAR_LIC``
charging      ``CHARGING``        ``CHARGING_SITE``   ``CHG_LIC``
both          both                both                both
============  ==================  ==================  =====================

Before the form is filled the ticks are unknown, so every kind is taken: a person who wants
**either** may apply for either.
"""

from typing import Any

from apps.licensing.enums import AppointmentPurpose, ChecklistKind, LicenceKind

from . import enums

# the licence kind of each tick, in the order they are issued
KIND_OF_WANTS: dict[str, str] = {
    "wants_garage": str(LicenceKind.GARAGE),
    "wants_charging": str(LicenceKind.CHARGING),
}

# the checklist kind of each tick
CHECKLIST_OF_WANTS: dict[str, str] = {
    "wants_garage": str(ChecklistKind.GARAGE_SITE),
    "wants_charging": str(ChecklistKind.CHARGING_SITE),
}

# the fee line of each tick (the licence fee, paid after the CRO's decision)
FEE_OF_WANTS: dict[str, str] = {
    "wants_garage": "GAR_LIC",
    "wants_charging": "CHG_LIC",
}

# every tick, in order (the garage first, then the charging point)
TICKS = ("wants_garage", "wants_charging")


def _sections(app: Any) -> dict[str, Any]:
    """The stored sections of an application (or of a form-data dict)."""
    if isinstance(app, dict):
        return (app.get("sections") or {}) if "sections" in app else (app or {})
    return (getattr(app, "form_data", None) or {}).get("sections") or {}


def wanted_ticks(app: Any) -> list[str]:
    """The ticks that are on: the garage, the charging point, or both.

    Before the form is filled (the application is created and the fee is paid) the ticks are
    unknown, so **every** tick is taken — a person who wants either may apply for either."""
    from .application_form import wanted_of

    sections = _sections(app)
    if not sections:
        return list(TICKS)
    wants = wanted_of(sections)
    return [tick for tick in TICKS if wants.get(tick)]


def licence_kinds(app: Any) -> list[str]:
    """The licence kinds this application asks for, in order."""
    return [KIND_OF_WANTS[tick] for tick in wanted_ticks(app) if tick in KIND_OF_WANTS]


def checklist_kinds(app: Any) -> tuple[str, ...]:
    """The checklist kinds the inspector fills for this application."""
    return tuple(
        CHECKLIST_OF_WANTS[tick] for tick in wanted_ticks(app) if tick in CHECKLIST_OF_WANTS
    )


def purposes(app: Any) -> tuple[str, ...]:
    """The appointment purposes of this application: the site visit — the garage inspector's
    visit to the premises."""
    return (str(AppointmentPurpose.SITE_VISIT),)


def fee_codes(app: Any) -> list[str]:
    """The licence fee lines this application pays: ``GAR_LIC`` and/or ``CHG_LIC``."""
    return [FEE_OF_WANTS[tick] for tick in wanted_ticks(app) if tick in FEE_OF_WANTS]


def fee_lines(app: Any, step: Any = None) -> list[tuple[str, int]]:
    """The lines of the licence-fee invoice: one line per tick, each of quantity one.

    The engine asks the module for the lines of a payment step (X7.2); a step that is not the
    licence fee of this application keeps its own ``fee_code``."""
    if step is not None and getattr(step, "code", "") != "LICENCE_FEE":
        code = getattr(step, "fee_code", "") or ""
        return [(code, 1)] if code else []
    return [(code, 1) for code in fee_codes(app)]


def kind_of_wants(wants_garage: bool, wants_charging: bool) -> list[str]:
    """The licence kinds for a pair of ticks (the renewal of one licence is about one kind)."""
    out: list[str] = []
    if wants_garage:
        out.append(str(LicenceKind.GARAGE))
    if wants_charging:
        out.append(str(LicenceKind.CHARGING))
    return out


def fee_code_of_kind(kind: str) -> str:
    """The fee line of one licence kind."""
    return (
        FEE_OF_WANTS["wants_garage"]
        if kind == str(LicenceKind.GARAGE)
        else FEE_OF_WANTS["wants_charging"]
    )


def checklist_kind_of_kind(kind: str) -> str:
    """The checklist kind of one licence kind."""
    return (
        CHECKLIST_OF_WANTS["wants_garage"]
        if kind == str(LicenceKind.GARAGE)
        else (CHECKLIST_OF_WANTS["wants_charging"])
    )


def garage_ticked(app: Any) -> bool:
    """Whether the application asks for a garage licence."""
    return "wants_garage" in wanted_ticks(app)


def charging_ticked(app: Any) -> bool:
    """Whether the application asks for a charging point licence."""
    return "wants_charging" in wanted_ticks(app)


# the limit kinds of the module (X7.1: the garage and/or the charging limit, by the ticks)
LIMIT_KINDS = enums.LIMIT_KINDS
