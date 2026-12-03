"""Cases, fines and accidents of a vehicle or a person, for the profile pages and the inspector's
panel (X4.2). Read only.

On a profile the reader sees what they may read anywhere else: each list is cut by their own case
and accident permissions and scopes. The inspector's panel is about the one vehicle of an
inspection they were given: its records without any person's name."""

from decimal import Decimal
from typing import Any

from django.db.models import F, Q, Sum
from django.utils import timezone

from apps.finance.enums import OPEN_INVOICE_STATUSES
from apps.licensing import selectors as licensing_selectors
from apps.licensing.enums import LicenceKind
from apps.person.models import Person

from . import selectors
from .enums import SubjectType
from .models import EnfAccident, EnfCase

LIMIT = 50  # rows of each kind on one panel; the lists have the rest
PERSON_LICENCES = (LicenceKind.DRIVING, LicenceKind.LEARNER)


def vehicle_cases(vehicle_id: Any) -> Q:
    return Q(registration__vehicle_id=vehicle_id) | Q(
        subject_type=SubjectType.VEHICLE, subject_id=vehicle_id
    )


def person_cases(person_id: Any) -> Q:
    """Cases a person pays, owned the vehicle of, or was named as the driver in: one driver
    whether filed from their profile, their licence or a vehicle."""
    return (
        Q(owner_person_id=person_id)
        | Q(vehicle_owner_person_id=person_id)
        | Q(driver_profile__person_id=person_id)
    )


def case_row(case: EnfCase) -> dict[str, Any]:
    invoice = case.fine_invoice
    balance = Decimal("0")
    if invoice is not None and invoice.status in OPEN_INVOICE_STATUSES:
        balance = invoice.total - invoice.paid_total
    return {
        "id": str(case.pk),
        "case_no": case.case_no,
        "on": timezone.localtime(case.filed_at).date().isoformat(),
        "offence_bn": case.offence_type.title_bn,
        "offence_en": case.offence_type.title_en,
        "amount": f"{case.fine_amount:.2f}",
        "status": case.status,
        "invoice_status": invoice.status if invoice else "",
        "balance": f"{balance:.2f}",
    }


def accident_row(accident: EnfAccident) -> dict[str, Any]:
    return {
        "id": str(accident.pk),
        "accident_no": accident.accident_no,
        "on": accident.accident_date.isoformat(),
        "place_bn": accident.location_bn,
        "place_en": accident.location_en,
        "status": accident.status,
    }


def _unpaid(cases: Any, payer: Person | None) -> str:
    """What is still owed on these cases; for a person's panel only what they are to pay."""
    rows = EnfCase.objects.filter(
        pk__in=cases.values("pk"), fine_invoice__status__in=OPEN_INVOICE_STATUSES
    )
    if payer is not None:
        rows = rows.filter(fine_invoice__payer_person=payer)
    owed = rows.aggregate(t=Sum(F("fine_invoice__total") - F("fine_invoice__paid_total")))["t"]
    return f"{Decimal(owed or 0):.2f}"


def _result(cases: Any, accidents: Any, payer: Person | None = None) -> dict[str, Any]:
    return {
        "cases": [case_row(c) for c in cases.order_by("-filed_at", "-case_no")[:LIMIT]],
        "accidents": [
            accident_row(a) for a in accidents.order_by("-accident_date", "-reported_at")[:LIMIT]
        ],
        "case_count": cases.count(),
        "accident_count": accidents.count(),
        "unpaid_total": _unpaid(cases, payer),
    }


def holder_of(user: Any, licence_id: Any) -> Person | None:
    """The person of a driving licence or learner permit the user may open."""
    licence = (
        licensing_selectors.readable_licences(user)
        .filter(pk=licence_id, kind__in=PERSON_LICENCES)
        .first()
    )
    return licence.holder_person if licence else None


def of_vehicle(user: Any, vehicle_id: Any) -> dict[str, Any]:
    cases = selectors.readable_cases(user).filter(
        pk__in=EnfCase.objects.filter(vehicle_cases(vehicle_id)).values("pk")
    )
    accidents = selectors.readable_accidents(user).filter(
        pk__in=EnfAccident.objects.filter(vehicles__vehicle_id=vehicle_id).values("pk")
    )
    return _result(cases, accidents)


def of_person(user: Any, person: Person) -> dict[str, Any]:
    cases = selectors.readable_cases(user).filter(
        pk__in=EnfCase.objects.filter(person_cases(person.pk)).values("pk")
    )
    accidents = selectors.readable_accidents(user).filter(
        pk__in=EnfAccident.objects.filter(selectors.person_accidents(person)).values("pk")
    )
    return _result(cases, accidents, payer=person)


def for_inspection(vehicle: Any) -> list[dict[str, Any]]:
    """The vehicle's own records for the officer inspecting it: no names, no payers."""
    items = [
        {
            "kind": "CASE",
            "number": row["case_no"],
            "on": row["on"],
            "title_bn": row["offence_bn"],
            "title_en": row["offence_en"],
            "amount": row["amount"],
            "status": row["status"],
            "unpaid": row["balance"] != "0.00",
        }
        for row in (
            case_row(c)
            for c in selectors.case_queryset()
            .filter(pk__in=EnfCase.objects.filter(vehicle_cases(vehicle.pk)).values("pk"))
            .order_by("-filed_at")[:LIMIT]
        )
    ]
    items += [
        {
            "kind": "ACCIDENT",
            "number": a.accident_no,
            "on": a.accident_date.isoformat(),
            "title_bn": a.location_bn,
            "title_en": a.location_en,
            "amount": "",
            "status": a.status,
            "unpaid": False,
        }
        for a in EnfAccident.objects.filter(vehicles__vehicle_id=vehicle.pk)
        .distinct()
        .order_by("-accident_date")[:LIMIT]
    ]
    return sorted(items, key=lambda i: i["on"], reverse=True)
