"""Structured addresses (R1.3): area → ward → colour zone, the override rules and outside-DSCC.

``resolve_address`` is a pure validator/deriver used by every form that takes an address
(person present/permanent, garage, application). It writes nothing.

Rules (docs/prompts/R1.3, decisions R-D3, R-D9):
* choosing an **area** fills the ward (the area's ward) and the colour zone (the area's effective
  zone: its override, else the ward's default);
* the person may pick another **ward**: ``ward_overridden`` is set, the zone stays the *area's*
  effective zone (zone lines follow roads, not wards);
* an area typed under **Other** needs a ward chosen by hand; the zone is that ward's default zone;
* a **permanent** address may be outside DSCC: free text, no area, ward or zone;
* the owner's **present** address must be inside DSCC (``require_inside``).
"""

from dataclasses import dataclass
from typing import Any

from apps.core.exceptions import BusinessRuleError
from apps.core.i18n import bn_digits

from . import area_services, area_text
from .models import Area, OpZone, Ward


@dataclass(frozen=True)
class ResolvedAddress:
    area: Area | None = None
    area_other_text: str = ""
    ward: Ward | None = None
    ward_overridden: bool = False
    op_zone: OpZone | None = None
    address_line: str = ""
    is_outside_dscc: bool = False
    outside_text: str = ""

    @property
    def is_empty(self) -> bool:
        return not (
            self.area or self.area_other_text or self.ward or self.address_line or self.outside_text
        )

    @property
    def text(self) -> str:
        """The display string kept in the old ``*_address`` column (Bangla first)."""
        if self.is_outside_dscc:
            return ", ".join(p for p in (self.address_line, self.outside_text) if p)
        parts = [self.address_line]
        if self.area is not None:
            parts.append(self.area.name_bn or self.area.name_en)
        elif self.area_other_text:
            parts.append(self.area_other_text)
        if self.ward is not None:
            parts.append(f"ওয়ার্ড নং {bn_digits(self.ward.number)}")
        return ", ".join(p for p in parts if p)


def _by_pk(model: Any, pk: Any, code: str) -> Any:
    obj = model.objects.filter(pk=str(pk), is_active=True).first()
    if obj is None:
        raise BusinessRuleError.from_code(code)
    return obj


def resolve_address(
    *,
    area_id: Any = None,
    area_other_text: str = "",
    ward_id: Any = None,
    address_line: str = "",
    is_outside_dscc: bool = False,
    outside_text: str = "",
    allow_outside: bool = False,
    require_inside: bool = False,
    require_area: bool = False,
) -> ResolvedAddress:
    """Validate and derive one address; raises ``BusinessRuleError`` (bn/en) when it is wrong."""
    line = area_text.clean(address_line or "")
    other = area_text.clean(area_other_text or "")
    outside = area_text.clean(outside_text or "")
    if is_outside_dscc:
        if not allow_outside:
            raise BusinessRuleError.from_code("ADDRESS_OUTSIDE_NOT_ALLOWED")
        if require_inside:
            raise BusinessRuleError.from_code("ADDRESS_MUST_BE_INSIDE")
        if not outside:
            raise BusinessRuleError.from_code("ADDRESS_OUTSIDE_TEXT_REQUIRED")
        return ResolvedAddress(address_line=line, is_outside_dscc=True, outside_text=outside)

    area = _by_pk(Area, area_id, "ADDRESS_AREA_UNKNOWN") if area_id else None
    ward = _by_pk(Ward, ward_id, "ADDRESS_WARD_UNKNOWN") if ward_id else None
    if area is not None:
        area = Area.objects.select_related("ward", "ward__op_zone", "op_zone_override").get(
            pk=area.pk
        )
        default_ward = area.ward
        zone: OpZone | None = area.op_zone_override or default_ward.op_zone
        chosen = ward or default_ward
        return ResolvedAddress(
            area=area,
            ward=chosen,
            ward_overridden=chosen.pk != default_ward.pk,
            op_zone=zone,  # decision R-D3: an overridden ward keeps the area's zone
            address_line=line,
        )
    if other:
        if ward is None:
            raise BusinessRuleError.from_code("ADDRESS_WARD_REQUIRED")
        return ResolvedAddress(
            area_other_text=other,
            ward=ward,
            op_zone=Ward.objects.select_related("op_zone").get(pk=ward.pk).op_zone,
            address_line=line,
        )
    if ward is not None or line:
        # a ward without an area is accepted as a partial address (a draft); a registration
        # needs the area (``require_area``)
        if require_area:
            raise BusinessRuleError.from_code("ADDRESS_AREA_REQUIRED")
        zone = Ward.objects.select_related("op_zone").get(pk=ward.pk).op_zone if ward else None
        return ResolvedAddress(ward=ward, op_zone=zone, address_line=line)
    if require_area or require_inside:
        raise BusinessRuleError.from_code("ADDRESS_AREA_REQUIRED")
    return ResolvedAddress()


def report_if_unlisted(*, actor: Any, address: ResolvedAddress, source_ref: str = "") -> None:
    """Put an "Other" area text into the R1.2 queue so an officer can add it to the ward list."""
    if address.area_other_text and address.ward is not None:
        area_services.report_unlisted(
            actor=actor, ward=address.ward, text=address.area_other_text, source_ref=source_ref
        )
