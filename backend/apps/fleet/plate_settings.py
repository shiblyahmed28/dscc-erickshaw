"""Licence plate settings (R5.2, Settings → Documents → Plate).

Stored in ``core_setting`` (group ``plate``): background colour, paper size, the vehicle label
printed before "নিবন্ধন নম্বর", and which expiry dates are printed. A change affects plates printed
afterwards only; every print keeps a snapshot of the settings it used (``fleet_document_print``).
"""

import re
from dataclasses import asdict, dataclass, field
from typing import Any

from apps.core import audit
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError
from apps.core.models import Setting

GROUP = "plate"
KEY = "PLATE_LAYOUT"
SIZES = {"A5": (210.0, 148.0), "A4": (297.0, 210.0)}  # landscape, mm
CUSTOM_MIN_MM = 80.0
CUSTOM_MAX_MM = 420.0
DATE_KEYS = ("registration", "renewal", "fitness")
DATE_LABELS_BN = {"registration": "নিবন্ধন", "renewal": "নবায়ন", "fitness": "ফিটনেস"}
_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


@dataclass(frozen=True)
class PlateLayout:
    background: str = "#F7D417"
    size: str = "A5"  # A5 | A4 | CUSTOM
    custom_width_mm: float = 210.0
    custom_height_mm: float = 148.0
    vehicle_label: str = "ই-রিকশা"
    show_dates: list[str] = field(default_factory=lambda: ["registration", "renewal", "fitness"])

    @property
    def size_mm(self) -> tuple[float, float]:
        if self.size == "CUSTOM":
            return self.custom_width_mm, self.custom_height_mm
        return SIZES[self.size]


def _err(code: str, **fmt: Any) -> BusinessRuleError:
    return BusinessRuleError.from_code(code, **fmt)


def get_layout() -> PlateLayout:
    row = Setting.objects.filter(code=KEY).first()
    stored = row.value if row is not None else {}
    known = {k: v for k, v in stored.items() if k in PlateLayout.__dataclass_fields__}
    return PlateLayout(**known)


def validate(data: dict[str, Any]) -> PlateLayout:
    """The layout for ``data`` (a full set of fields) or a ``PLATE_SETTING_INVALID`` error."""
    layout = PlateLayout(**{k: v for k, v in data.items() if k in PlateLayout.__dataclass_fields__})
    if not _HEX.match(layout.background):
        raise _err("PLATE_SETTING_INVALID", field="background")
    if layout.size not in (*SIZES, "CUSTOM"):
        raise _err("PLATE_SETTING_INVALID", field="size")
    for value in (layout.custom_width_mm, layout.custom_height_mm):
        if layout.size == "CUSTOM" and not CUSTOM_MIN_MM <= float(value) <= CUSTOM_MAX_MM:
            raise _err("PLATE_SETTING_INVALID", field="custom size")
    label = layout.vehicle_label.strip()
    if not label or len(label) > 40:
        raise _err("PLATE_SETTING_INVALID", field="vehicle_label")
    unknown = [d for d in layout.show_dates if d not in DATE_KEYS]
    if unknown:
        raise _err("PLATE_SETTING_INVALID", field="show_dates")
    return PlateLayout(
        background=layout.background.upper(),
        size=layout.size,
        custom_width_mm=float(layout.custom_width_mm),
        custom_height_mm=float(layout.custom_height_mm),
        vehicle_label=label,
        show_dates=[d for d in DATE_KEYS if d in layout.show_dates],
    )


def save_layout(*, actor: Any, data: dict[str, Any], request: Any = None) -> PlateLayout:
    before = get_layout()
    layout = validate({**asdict(before), **data})
    Setting.objects.update_or_create(code=KEY, defaults={"group": GROUP, "value": asdict(layout)})
    audit.record(
        actor=actor,
        action=AuditAction.UPDATE,
        entity="core.setting",
        entity_id=KEY,
        before=asdict(before),
        after=asdict(layout),
        request=request,
    )
    return layout
