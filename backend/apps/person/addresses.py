"""Structured person addresses (R1.3): turn the form's area/ward/outside inputs into the model
columns using ``geo.address.resolve_address``.

A block (present or permanent) is *structured* when the input carries one of its structured keys.
Old callers that only send the free-text ``present_address`` / ``permanent_address`` and
``present_ward`` keep working unchanged (data import, older tests); the screens use the
structured keys, so no screen asks for free text any more.
"""

from typing import Any

from apps.geo import address as geo_address
from apps.geo.models import Area, Ward

PRESENT_KEYS = ("present_area", "present_area_other_text", "present_address_line")
PERMANENT_KEYS = (
    "permanent_area",
    "permanent_area_other_text",
    "permanent_ward",
    "permanent_address_line",
    "permanent_is_outside_dscc",
    "permanent_outside_text",
)
STRUCTURED_KEYS = (*PRESENT_KEYS, *PERMANENT_KEYS)


def _pk(value: Any) -> Any:
    return getattr(value, "pk", value)


def _current(person: Any, prefix: str, key: str) -> Any:
    if person is None:
        return None
    return getattr(person, f"{prefix}_{key}_id" if key in ("area", "ward") else f"{prefix}_{key}")


def _apply(
    fields: dict[str, Any], person: Any, prefix: str, *, allow_outside: bool
) -> dict[str, Any]:
    """The resolved columns of one block, with the input overriding the saved values."""

    def pick(key: str, default: Any = "") -> Any:
        full = f"{prefix}_{key}"
        if full in fields:
            return fields[full]
        saved = _current(person, prefix, key)
        return default if saved is None else saved

    resolved = geo_address.resolve_address(
        area_id=_pk(pick("area", None)),
        area_other_text=pick("area_other_text"),
        ward_id=_pk(pick("ward", None)),
        address_line=pick("address_line"),
        is_outside_dscc=bool(pick("is_outside_dscc", False)) if allow_outside else False,
        outside_text=pick("outside_text") if allow_outside else "",
        allow_outside=allow_outside,
    )
    out: dict[str, Any] = {
        f"{prefix}_area": resolved.area,
        f"{prefix}_area_other_text": resolved.area_other_text,
        f"{prefix}_ward": resolved.ward,
        f"{prefix}_ward_overridden": resolved.ward_overridden,
        f"{prefix}_op_zone": resolved.op_zone,
        f"{prefix}_address_line": resolved.address_line,
        f"{prefix}_address": resolved.text,
    }
    if allow_outside:
        out["permanent_is_outside_dscc"] = resolved.is_outside_dscc
        out["permanent_outside_text"] = resolved.outside_text
    return out


def expand(fields: dict[str, Any], person: Any = None) -> dict[str, Any]:
    """``fields`` with the structured blocks resolved (validation errors raise
    ``BusinessRuleError``). Unrelated fields pass through untouched."""
    out = dict(fields)
    ward_only = (
        "present_ward" in fields and person is not None and getattr(person, "present_area_id", None)
    )
    if any(k in fields for k in PRESENT_KEYS) or ward_only:
        out.update(_apply(fields, person, "present", allow_outside=False))
    if any(k in fields for k in PERMANENT_KEYS):
        out.update(_apply(fields, person, "permanent", allow_outside=True))
    return out


def area_unlisted(fields: dict[str, Any]) -> list[tuple[str, Ward | None]]:
    """Blocks whose "Other" text should reach the unlisted-areas queue: ``(text, ward)``."""
    out: list[tuple[str, Ward | None]] = []
    for prefix in ("present", "permanent"):
        text = fields.get(f"{prefix}_area_other_text")
        if text and not fields.get(f"{prefix}_area"):
            out.append((text, fields.get(f"{prefix}_ward")))
    return out


__all__ = ["STRUCTURED_KEYS", "Area", "area_unlisted", "expand"]
