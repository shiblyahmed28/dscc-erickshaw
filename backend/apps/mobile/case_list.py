"""``GET /mobile/cases/`` and ``/mobile/cases/<id>/`` (M2.2): the officer's cases, read only."""

from datetime import timedelta
from typing import Any

from django.http import Http404
from django.utils import timezone

from apps.core.permissions import user_has_permission
from apps.enforcement import selectors
from apps.enforcement.enums import CaseStatus
from apps.enforcement.models import EnfCase
from apps.finance.enums import OPEN_INVOICE_STATUSES, InvoiceStatus

from . import profiles

# whoever files cases may read back their own; others need the web's reading rights
PERMISSIONS = (*selectors.READ_CASES, "violation.record")
PERIODS = {"today": 0, "7d": 6, "30d": 29}


def queryset() -> Any:
    return EnfCase.objects.select_related(
        "offence_type", "registration", "owner_person", "fine_invoice", "police_division"
    )


def visible(user: Any, *, mine: bool) -> Any:
    if mine:
        return queryset().filter(filed_by=user)
    if not any(user_has_permission(user, p) for p in selectors.READ_CASES):
        return queryset().none()
    return queryset().filter(pk__in=selectors.readable_cases(user).values("pk"))


def listing(user: Any, *, mine: bool = True, period: str = "") -> Any:
    qs = visible(user, mine=mine)
    if period in PERIODS:
        since = timezone.localdate() - timedelta(days=PERIODS[period])
        qs = qs.filter(filed_at__date__gte=since)
    return qs.order_by("-filed_at")


def payment(case: EnfCase) -> dict[str, str]:
    invoice = case.fine_invoice
    if case.status == CaseStatus.WITHDRAWN or invoice is None:
        return {"code": "NONE", "label_bn": "প্রযোজ্য নয়", "label_en": "None", "colour": "grey"}
    if invoice.status in OPEN_INVOICE_STATUSES:
        return {"code": "UNPAID", "label_bn": "অপরিশোধিত", "label_en": "Unpaid", "colour": "red"}
    if invoice.status == InvoiceStatus.PAID:
        return {"code": "PAID", "label_bn": "পরিশোধিত", "label_en": "Paid", "colour": "green"}
    return {"code": "NONE", "label_bn": "বাতিল", "label_en": "Cancelled", "colour": "grey"}


def _subject(case: EnfCase) -> tuple[str, str]:
    if case.registration is not None:
        return (case.registration.plate_no_bn, case.registration.plate_no_en)
    if case.licence_no:
        return (case.licence_no, case.licence_no)
    person = case.owner_person
    if person is None:
        return ("", "")
    return (person.name_bn, person.name_en or person.name_bn)


def row(case: EnfCase) -> dict[str, Any]:
    subject = _subject(case)
    invoice = case.fine_invoice
    amount = invoice.total if invoice else case.fine_amount
    return {
        "id": str(case.pk),
        "case_number": case.case_no,
        "subject_bn": subject[0],
        "subject_en": subject[1],
        "offence_bn": case.offence_type.title_bn,
        "offence_en": case.offence_type.title_en,
        "amount": f"{amount:.2f}",
        "payment": payment(case),
        "filed_at": case.filed_at.isoformat(),
    }


def detail(user: Any, pk: str) -> dict[str, Any]:
    case = (visible(user, mine=True) | visible(user, mine=False)).filter(pk=pk).first()
    if case is None:
        raise Http404
    words = profiles.CASE_STATUS_WORDS.get(case.status, (case.status, case.status))
    person = case.owner_person
    division = case.police_division
    return {
        **row(case),
        "status_bn": words[0],
        "status_en": words[1],
        "place": case.place,
        "note": case.notes,
        "is_repeat": case.is_repeat,
        "division_bn": division.name_bn if division else "",
        "division_en": division.name_en if division else "",
        "payer_bn": person.name_bn if person else "",
        "payer_en": (person.name_en or person.name_bn) if person else "",
        "due_date": case.fine_invoice.due_date.isoformat() if case.fine_invoice else None,
        "photo_ids": [
            str(e.file_id)
            for e in case.evidence.select_related("file").order_by("created_at")
            if e.file.mime_type.startswith("image/")
        ],
    }
