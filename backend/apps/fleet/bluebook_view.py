# ruff: noqa: RUF001  (Bangla digits and words, as in the other Bangla documents)
"""What the Blue Book PDF prints, in Bangla (X2.4, ``REVISION_X.md`` §4).

``bangla_view`` turns the stored snapshot (``bluebook.display_snapshot``) into display strings:
Bangla field values from the master ``*_bn`` fields, Bangla digits and dates, status words from
``bluebook_labels``. Only values stored in English stay as stored: the codes and numbers that
carry Latin letters (registration, chassis, motor, case, invoice and certificate numbers, the
garage number, an e-mail) and a model name. Plain numbers (NID, mobile, seats, years, wards,
amounts) get Bangla digits. Nothing is masked (ADR-X01)."""

from datetime import date
from decimal import Decimal
from typing import Any

from apps.core.i18n import bn_digits

from . import bluebook_labels as L

NONE = "নেই"


def _date(iso: str) -> str:
    from apps.compliance.documents import date_bn

    return date_bn(date.fromisoformat(iso)) if iso else ""


def _money(amount: str) -> str:
    return f"৳ {bn_digits(f'{Decimal(amount):,.2f}')}" if amount != "" else ""


def _text(value: Any) -> str:
    """A stored Bangla (or free-text) value with Bangla digits."""
    return bn_digits(value) if value not in (None, "") else ""


def _name(block: dict[str, Any]) -> str:
    return _text(block.get("name_bn") or block.get("name_en") or "")


def _chip_text(chip: dict[str, Any] | None) -> str:
    """The Blue Book's line for the chassis chip (X13.2); empty when the chassis has none."""
    if not chip:
        return ""
    if chip.get("outcome") == "PASS":
        return f"আছে; পরিদর্শনে যাচাই হয়েছে ({_date(chip['checked_on'])})"
    return "আছে"


def bangla_view(snap: dict[str, Any]) -> dict[str, Any]:
    reg, zone, vehicle = snap["registration"], snap["zone"], snap["vehicle"]
    owner, garage = snap.get("owner"), snap.get("garage")
    return {
        "registration_no": reg["registration_no"],
        "plate": reg["plate_no_bn"],
        "first_registered_on": _date(reg["first_registered_on"]),
        "valid_from": _date(reg["valid_from"]),
        "valid_until": _date(reg["valid_until"]),
        "economic_life_end": _date(reg["economic_life_end"]),
        "issued_on": _date(snap["issued_on"]),
        "zone": {
            "code": zone["code"],
            "name": _text(zone["name_bn"]),
            "colour": _text(zone["colour_name_bn"]),
            "colour_hex": zone["colour_hex"],
        },
        "vehicle": {
            "chassis_no": vehicle["chassis_no"],
            "motor_no": vehicle["motor_no"],
            "model": vehicle["model"],
            "manufacturer": _name(vehicle["manufacturer"]),
            "seats": _text(vehicle["passenger_capacity"]),
            "colour": _text(vehicle["body_colour"]),
            "year": _text(vehicle["manufacture_year"]),
            "chip": _chip_text(vehicle.get("chassis_chip")),
        },
        "owner": (
            {
                "name": _name(owner),
                "nid": _text(owner.get("nid")),
                "address": _text(owner.get("address")),
                "mobile": _text(owner.get("mobile")),
            }
            if owner
            else None
        ),
        "garage": (
            {
                "garage_no": garage["garage_no"],
                "name": _name(garage),
                "address": _text(garage.get("address_bn") or garage.get("address_en")),
                "ward": _text(garage["ward_number"]),
                "charging": L.YES if garage["has_charging"] else L.NO,
                "solar": L.YES if garage["uses_solar"] else L.NO,
                "charging_licence_no": garage["charging_licence_no"],
            }
            if garage
            else None
        ),
        "drivers": [
            {"name": _name(d), "shift": L.word(L.SHIFT, d["shift"])} for d in snap["drivers"]
        ],
        "records": _records(snap.get("records")),
    }


def _records(rec: dict[str, Any] | None) -> dict[str, Any] | None:
    if rec is None:  # a Blue Book printed before X2.4 has none until its next regeneration
        return None
    fitness = rec["fitness"]
    return {
        "as_of": _date(rec["as_of"]),
        "fitness": (
            {
                "cert_no": fitness["cert_no"],
                "status": L.word(L.CERT_STATUS, fitness["status"]),
                "issued_on": _date(fitness["issued_on"]),
                "valid_until": _date(fitness["valid_until"]),
            }
            if fitness
            else None
        ),
        "cycles": [
            {
                "cycle": _text(c["cycle_no"]),
                "period": f"{_date(c['period_start'])} – {_date(c['period_end'])}",
                "status": L.word(L.CYCLE_STATUS, c["status"]),
                "invoice_no": c["invoice_no"],
                "invoice_status": L.word(L.INVOICE_STATUS, c["invoice_status"]),
                "total": _money(c["total"]),
            }
            for c in rec["cycles"]
        ],
        "dues": [
            {
                "invoice_no": d["invoice_no"],
                "kind": L.word(L.INVOICE_KIND, d["kind"]),
                "due_date": _date(d["due_date"]),
                "balance": _money(d["balance"]),
            }
            for d in rec["dues"]
        ],
        "dues_total": _money(rec["dues_total"]),
        "services": [_service(s) for s in rec["services"]],
        "cases": [
            {
                "on": _date(c["on"]),
                "case_no": c["case_no"],
                "offence": _text(c["offence_bn"]),
                "amount": _money(c["amount"]),
                "status": L.word(L.CASE_STATUS, c["status"]),
            }
            for c in rec["cases"]
        ],
        "open_fines": _money(f"{_open_fines(rec['cases']):.2f}"),
        "accidents": [
            {
                "on": _date(a["on"]),
                "accident_no": a["accident_no"],
                "location": _text(a["location"]),
                "status": L.word(L.ACCIDENT_STATUS, a["status"]),
            }
            for a in rec["accidents"]
        ],
    }


def _open_fines(cases: list[dict[str, Any]]) -> Decimal:
    """The fines of the cases still FILED: what is owed, not what was settled."""
    return sum((Decimal(c["amount"]) for c in cases if c["status"] == "FILED"), Decimal("0"))


def _service(row: dict[str, Any]) -> dict[str, str]:
    if row["kind"] == "SERVICE":
        what = L.word(L.SERVICE_TYPE, row["type"])
        ref = row["ref"]
    elif row["kind"] == "STATUS":
        what = f"অবস্থা: {L.word(L.REGISTRATION_STATUS, row['to'])}"
        if row.get("reason"):
            what += f" — {_text(row['reason'])}"
        ref = ""
    else:  # PLATE
        what = f"নম্বর প্লেট পরিবর্তন: {_text(row['old'])} → {_text(row['new'])}"
        if row.get("reason"):
            what += f" — {_text(row['reason'])}"
        ref = ""
    return {"on": _date(row["on"]), "what": what, "ref": ref}
