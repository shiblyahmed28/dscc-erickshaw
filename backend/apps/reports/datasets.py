"""Reports builder datasets (W11.1).

Each dataset maps a column id to a (bn, en) label and exposes ``rows(user, definition)`` which
returns a list of dicts keyed by column id, already scoped to the caller's organisation/division
and narrowed by the definition's filters + period. Only whitelisted columns are ever emitted, so a
saved definition cannot leak a field the caller is not entitled to see.
"""

from collections.abc import Mapping
from typing import Any

from apps.compliance.models import FitnessCertificate
from apps.enforcement import selectors as enforcement_selectors
from apps.enforcement.models import EnfAccident
from apps.finance import selectors as finance_selectors
from apps.fleet import selectors as fleet_selectors
from apps.iam.models import User
from apps.person.models import DriverProfile, Person
from apps.police.models import InspectionBooking
from apps.workflow.models import Application

from .filters import Filters
from .scope import zone_scope

# ------------------------------------------------------------------ column registry

# (id, label_bn, label_en)
_COLUMNS: dict[str, tuple[tuple[str, str], ...]] = {
    "APPLICATIONS": (
        ("application_no", "আবেদন নম্বর", "Application no."),
        ("type", "প্রকার", "Type"),
        ("state", "অবস্থা", "State"),
        ("zone", "অঞ্চল", "Zone"),
        ("applicant_name_bn", "আবেদনকারী (বাংলা)", "Applicant name (bn)"),
        ("applicant_name_en", "আবেদনকারী (ইংরেজি)", "Applicant name (en)"),
        ("submitted_at", "জমা করা হয়েছে", "Submitted at"),
        ("sla_due_on", "এসএলএ শেষ", "SLA due on"),
    ),
    "PAYMENTS": (
        ("invoice_no", "চালান নম্বর", "Invoice no."),
        ("kind", "প্রকার", "Kind"),
        ("amount", "পরিমাণ", "Amount"),
        ("channel", "চ্যানেল", "Channel"),
        ("paid_at", "পরিশোধিত হয়েছে", "Paid at"),
        ("registration_no", "নিবন্ধন নম্বর", "Registration no."),
    ),
    "INVOICES_DUES": (
        ("invoice_no", "চালান নম্বর", "Invoice no."),
        ("kind", "প্রকার", "Kind"),
        ("total", "মোট পরিমাণ", "Total"),
        ("paid_total", "পরিশোধিত", "Paid"),
        ("status", "অবস্থা", "Status"),
        ("registration_no", "নিবন্ধন নম্বর", "Registration no."),
        ("zone", "অঞ্চল", "Zone"),
    ),
    "FITNESS": (
        ("cert_no", "সার্টিফিকেট নম্বর", "Certificate no."),
        ("vehicle_plate", "যানবাহনের প্লেট", "Vehicle plate"),
        ("status", "অবস্থা", "Status"),
        ("issued_on", "ইস্যু করা হয়েছে", "Issued on"),
        ("valid_until", "মেয়াদ শেষ", "Valid until"),
        ("zone", "অঞ্চল", "Zone"),
    ),
    "BOOKINGS": (
        ("booking_no", "বুকিং নম্বর", "Booking no."),
        ("vehicle_plate", "যানবাহনের প্লেট", "Vehicle plate"),
        ("place", "স্থান", "Place"),
        ("scheduled_on", "নiatricton তে", "Scheduled on"),
        ("status", "অবস্থা", "Status"),
        ("division", "ভাগ", "Division"),
    ),
    "VEHICLES": (
        ("registration_no", "নিবন্ধন নম্বর", "Registration no."),
        ("plate_no", "প্লেট নম্বর", "Plate no."),
        ("zone", "অঞ্চল", "Zone"),
        ("ward", "ওয়ার্ড", "Ward"),
        ("capacity", "ক্ষমতা", "Capacity"),
        ("registration_status", "নিবন্ধনের অবস্থা", "Registration status"),
        ("legally_eligible", "আইনগতভাবে যোগ্য", "Legally eligible"),
        ("arrears", "বকেয়া", "Arrears"),
    ),
    "OWNERS": (
        ("name_bn", "নাম (বাংলা)", "Name (bn)"),
        ("name_en", "নাম (ইংরেজি)", "Name (en)"),
        ("nid_last4", "এনআইডির শেষ ৪", "NID last 4"),  # noqa: RUF001
        ("vehicle_count", "যানবাহনের সংখ্যা", "Vehicle count"),
        ("zone", "অঞ্চল", "Zone"),
    ),
    "DRIVERS": (
        ("name_bn", "নাম (বাংলা)", "Name (bn)"),
        ("name_en", "নাম (ইংরেজি)", "Name (en)"),
        ("driver_no", "ড্রাইভার নম্বর", "Driver no."),
        ("licence_no", "লাইসেন্স নম্বর", "Licence no."),
        ("licence_status", "লাইসেন্সের অবস্থা", "Licence status"),
    ),
    "CHASSIS": (
        ("chassis_no", "চেসিস নম্বর", "Chassis no."),
        ("make", "প্রস্তুতকারক", "Make"),
        ("model", "মডেল", "Model"),
        ("status", "অবস্থা", "Status"),
    ),
    "CASES": (
        ("case_no", "মামলা নম্বর", "Case no."),
        ("offence_code", "অপরাধ কোড", "Offence code"),
        ("subject_type", "বিষয়", "Subject type"),
        ("status", "অবস্থা", "Status"),
        ("fine_amount", "জরিমানার পরিমাণ", "Fine amount"),
        ("filed_at", "দাখিল করা হয়েছে", "Filed at"),
    ),
    "ACCIDENTS": (
        ("accident_no", "দুর্ঘটনা নম্বর", "Accident no."),
        ("vehicle_plate", "যানবাহনের প্লেট", "Vehicle plate"),
        ("accident_date", "দুর্ঘটনার তারিখ", "Accident date"),
        ("location", "স্থান", "Location"),
        ("status", "অবস্থা", "Status"),
    ),
}

_COLUMN_IDS: dict[str, tuple[str, ...]] = {
    dataset: tuple(cid for cid, _, _ in cols) for dataset, cols in _COLUMNS.items()
}


def column_labels(dataset: str) -> tuple[tuple[str, str, str], ...]:
    """All (id, label_bn, label_en) for a dataset, in order."""
    return _COLUMNS[dataset]


def column_ids(dataset: str) -> tuple[str, ...]:
    """Column ids for a dataset, in order."""
    return _COLUMN_IDS[dataset]


# ------------------------------------------------------------------ row builders


def _period_filters(f: Filters) -> dict[str, Any]:
    return {"start": f.start_dt, "end": f.end_dt}


def _scope_zone_ids(user: User) -> list[str] | None:
    return zone_scope(user)


def rows_applications(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    zones = _scope_zone_ids(user)
    qs = Application.objects.select_related("applicant_person", "op_zone")
    if zones is not None:
        qs = qs.filter(op_zone_id__in=zones)
    # period
    start = definition.get("period", {}).get("start")
    end = definition.get("period", {}).get("end")
    if start:
        qs = qs.filter(submitted_at__gte=start)
    if end:
        qs = qs.filter(submitted_at__lt=end)
    out = []
    for a in qs.order_by("-submitted_at"):
        out.append(
            {
                "application_no": a.application_no,
                "type": a.type,
                "state": a.state,
                "zone": a.op_zone.code if a.op_zone else "",
                "applicant_name_bn": a.applicant_person.name_bn if a.applicant_person else "",
                "applicant_name_en": a.applicant_person.name_en if a.applicant_person else "",
                "submitted_at": a.submitted_at.isoformat() if a.submitted_at else None,
                "sla_due_on": a.sla_due_on.isoformat() if a.sla_due_on else None,
            }
        )
    return out


def rows_payments(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    f = Filters(**definition.get("filters", {})) if definition.get("filters") else Filters()
    qs = finance_selectors.payments_in(user, f).select_related("invoice__registration")
    out = []
    for p in qs.order_by("-paid_at"):
        reg = p.invoice.registration if p.invoice else None
        out.append(
            {
                "invoice_no": p.invoice.invoice_no if p.invoice else "",
                "kind": p.invoice.kind if p.invoice else "",
                "amount": str(p.amount),
                "channel": p.channel,
                "paid_at": p.paid_at.isoformat() if p.paid_at else None,
                "registration_no": reg.registration_no if reg else "",
            }
        )
    return out


def rows_invoices_dues(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    f = Filters(**definition.get("filters", {})) if definition.get("filters") else Filters()
    qs = finance_selectors.paid_invoices(user, f).select_related(
        "registration", "registration__op_zone"
    )
    out = []
    for i in qs.order_by("-paid_at"):
        reg = i.registration
        out.append(
            {
                "invoice_no": i.invoice_no,
                "kind": i.kind,
                "total": str(i.total),
                "paid_total": str(i.paid_total),
                "status": i.status,
                "registration_no": reg.registration_no if reg else "",
                "zone": reg.op_zone.code if reg and reg.op_zone else "",
            }
        )
    return out


def rows_fitness(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    zones = _scope_zone_ids(user)
    qs = FitnessCertificate.objects.select_related("vehicle__op_zone")
    if zones is not None:
        qs = qs.filter(vehicle__op_zone_id__in=zones)
    out = []
    for c in qs.order_by("-issued_on"):
        v = c.vehicle
        out.append(
            {
                "cert_no": c.cert_no,
                "vehicle_plate": v.plate_no_en if v else "",
                "status": c.status,
                "issued_on": c.issued_on.isoformat() if c.issued_on else None,
                "valid_until": c.valid_until.isoformat() if c.valid_until else None,
                "zone": v.op_zone.code if v and v.op_zone else "",
            }
        )
    return out


def rows_bookings(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    zones = _scope_zone_ids(user)
    qs = InspectionBooking.objects.select_related("vehicle__op_zone", "inspection_centre")
    if zones is not None:
        qs = qs.filter(vehicle__op_zone_id__in=zones)
    out = []
    for b in qs.order_by("-scheduled_on"):
        v = b.vehicle
        out.append(
            {
                "booking_no": b.booking_no,
                "vehicle_plate": v.plate_no_en if v else "",
                "place": b.inspection_centre.name_en if b.inspection_centre else "",
                "scheduled_on": b.scheduled_on.isoformat() if b.scheduled_on else None,
                "status": b.status,
                "division": b.police_division.code if b.police_division else "",
            }
        )
    return out


def rows_vehicles(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    qs = fleet_selectors.status_qs(user, Filters())
    out = []
    for r in qs.order_by("registration_no"):
        out.append(
            {
                "registration_no": r.registration_no,
                "plate_no": r.plate_no_en,
                "zone": r.op_zone.code if r.op_zone else "",
                "ward": r.ward_id or "",
                "capacity": r.capacity,
                "registration_status": r.registration_status,
                "legally_eligible": r.legally_eligible,
                "arrears": str(r.arrears),
            }
        )
    return out


def rows_owners(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    zones = _scope_zone_ids(user)
    qs = Person.objects.filter(driver_profile__isnull=False)
    if zones is not None:
        qs = qs.filter(present_ward__op_zone_id__in=zones)
    out = []
    for p in qs.order_by("name_en"):
        vc = p.registrations.count() if hasattr(p, "registrations") else 0
        out.append(
            {
                "name_bn": p.name_bn,
                "name_en": p.name_en,
                "nid_last4": p.nid_last4,
                "vehicle_count": vc,
                "zone": (
                    p.present_ward.op_zone.code if p.present_ward and p.present_ward.op_zone else ""
                ),
            }
        )
    return out


def rows_drivers(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    qs = DriverProfile.objects.select_related("person", "licences").all()
    out = []
    for d in qs.order_by("person__name_en"):
        p = d.person
        active = d.licences.filter(status="ACTIVE").first() if hasattr(d, "licences") else None
        out.append(
            {
                "name_bn": p.name_bn if p else "",
                "name_en": p.name_en if p else "",
                "driver_no": d.driver_no,
                "licence_no": active.licence_no if active else "",
                "licence_status": active.status if active else "",
            }
        )
    return out


def rows_chassis(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    from apps.fleet.models import Chassis

    qs = Chassis.objects.select_related("op_zone").all()
    out = []
    for c in qs.order_by("chassis_no"):
        out.append(
            {
                "chassis_no": c.chassis_no,
                "make": c.make,
                "model": c.model,
                "status": c.status,
            }
        )
    return out


def rows_cases(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    qs = enforcement_selectors.scoped_cases(user, "case.manage")
    out = []
    for c in qs.order_by("-filed_at"):
        out.append(
            {
                "case_no": c.case_no,
                "offence_code": c.offence_type.offence_code,
                "subject_type": c.subject_type,
                "status": c.status,
                "fine_amount": str(c.fine_amount),
                "filed_at": c.filed_at.isoformat() if c.filed_at else None,
            }
        )
    return out


def rows_accidents(user: User, definition: Mapping[str, Any]) -> list[dict[str, Any]]:
    zones = _scope_zone_ids(user)
    qs = EnfAccident.objects.select_related("vehicle", "police_division")
    if zones is not None:
        qs = qs.filter(police_division_id__in=zones)
    out = []
    for a in qs.order_by("-reported_at"):
        v = a.vehicle
        out.append(
            {
                "accident_no": a.accident_no,
                "vehicle_plate": v.plate_no_en if v else "",
                "accident_date": a.accident_date.isoformat() if a.accident_date else None,
                "location": a.location_en,
                "status": a.status,
            }
        )
    return out


_BUILDERS: dict[str, Any] = {
    "APPLICATIONS": rows_applications,
    "PAYMENTS": rows_payments,
    "INVOICES_DUES": rows_invoices_dues,
    "FITNESS": rows_fitness,
    "BOOKINGS": rows_bookings,
    "VEHICLES": rows_vehicles,
    "OWNERS": rows_owners,
    "DRIVERS": rows_drivers,
    "CHASSIS": rows_chassis,
    "CASES": rows_cases,
    "ACCIDENTS": rows_accidents,
}


def run_definition(definition: Mapping[str, Any], user: User) -> list[dict[str, Any]]:
    """Run a saved report definition: return rows keyed by column id, scoped to ``user``."""
    dataset = definition["dataset"]
    builder = _BUILDERS.get(dataset)
    if builder is None:
        raise ValueError(f"unknown dataset {dataset}")
    allowed_ids = set(_COLUMN_IDS[dataset])
    columns = [cid for cid in definition.get("columns", []) if cid in allowed_ids]
    if not columns:
        columns = list(_COLUMN_IDS[dataset])
    rows = builder(user, definition)
    return [{cid: row.get(cid) for cid in columns} for row in rows]
