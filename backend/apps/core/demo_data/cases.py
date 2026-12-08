"""Stage 5: traffic cases (some fines paid) and accidents on the demo vehicles."""

from datetime import timedelta
from typing import Any

from django.utils import timezone

from apps.core.demo_data import kit
from apps.enforcement import services as enforcement
from apps.enforcement.models import EnfAccident, EnfCase, EnfOffenceType
from apps.finance import invoices
from apps.police.models import PoliceDivision

_PLACES = (
    ("গুলিস্তান মোড়", "Gulistan crossing"),
    ("যাত্রাবাড়ী চৌরাস্তা", "Jatrabari crossroads"),
    ("লালবাগ কেল্লা রোড", "Lalbagh Fort road"),
    ("সায়েদাবাদ বাস টার্মিনাল", "Sayedabad bus terminal"),
)


def stock(actor: Any, counts: kit.Counts, registrations: list[Any]) -> tuple[int, int]:
    """(cases made, accidents made). The first ``cases_paid`` fines are paid."""
    division = PoliceDivision.objects.order_by("sort_order", "code").first()
    offences = list(EnfOffenceType.objects.order_by("offence_code")[:4])
    if division is None or not offences or not registrations:
        raise RuntimeError("no police division, offence or registration for the cases")
    cases = 0
    for n in range(counts.cases_paid + counts.cases_unpaid):
        # one case per vehicle, round again with another offence when there are fewer vehicles
        vehicle = registrations[n % len(registrations)].vehicle
        offence = offences[(n // len(registrations)) % len(offences)]
        if EnfCase.objects.filter(subject_id=vehicle.pk, offence_type=offence).exists():
            continue
        case = enforcement.file_case(
            actor=actor,
            offence_code=offence.offence_code,
            subject_type="VEHICLE",
            subject_id=vehicle.pk,
            police_division_id=division.pk,
            request=None,
        )
        if n < counts.cases_paid and case.fine_invoice is not None:
            invoices.mock_pay(actor=actor, invoice_id=case.fine_invoice.pk)
        cases += 1

    accidents = 0
    for n in range(counts.accidents):
        place_bn, place_en = _PLACES[n % len(_PLACES)]
        place_en = f"{place_en} (demo {n + 1})"
        if EnfAccident.objects.filter(location_en=place_en).exists():
            continue
        enforcement.record_accident(
            actor=actor,
            police_division_id=division.pk,
            accident_date=timezone.localdate() - timedelta(days=3 + n * 5),
            location_bn=place_bn,
            location_en=place_en,
            vehicle_id=registrations[-(n % len(registrations)) - 1].vehicle.pk,
            description_bn="অন্য যানের সাথে হালকা সংঘর্ষ",
            description_en="A light collision with another vehicle",
        )
        accidents += 1
    return cases, accidents
