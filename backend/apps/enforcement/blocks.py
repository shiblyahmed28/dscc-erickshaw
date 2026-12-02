"""What an unpaid traffic fine stops (X4.1, ADR-X37), behind ``ENF_UNPAID_FINE_BLOCKS_SERVICES``.

A fine is unpaid while its case is FILED and its invoice still has money owing. A vehicle is
blocked by the cases about it, whoever is to pay (so it stays blocked after a transfer); a driving
licence by the cases about the licence and by every fine its holder owes as a driver."""

from typing import Any

from django.db.models import Q

from apps.core import settings_store
from apps.core.exceptions import BusinessRuleError
from apps.finance.enums import OPEN_INVOICE_STATUSES

from .enums import CaseStatus, PayerRole, SubjectType
from .models import EnfCase

SETTING = "ENF_UNPAID_FINE_BLOCKS_SERVICES"
SHOWN = 3  # case numbers named in the officer's message


def unpaid_cases(*, vehicle: Any = None, licence: Any = None) -> Any:
    about = Q(pk__in=[])
    if vehicle is not None:
        about |= Q(registration__vehicle=vehicle) | Q(
            subject_type=SubjectType.VEHICLE, subject_id=vehicle.pk
        )
    if licence is not None:
        about |= Q(subject_type=SubjectType.DRIVING_LICENCE, subject_id=licence.pk)
        if licence.holder_person_id:
            about |= Q(payer_role=PayerRole.DRIVER, owner_person_id=licence.holder_person_id)
    return (
        EnfCase.objects.filter(
            about, status=CaseStatus.FILED, fine_invoice__status__in=OPEN_INVOICE_STATUSES
        )
        .order_by("filed_at", "case_no")
        .distinct()
    )


def check(vehicle: Any, licence: Any) -> None:
    if not settings_store.get_value(SETTING):
        return
    numbers = list(
        unpaid_cases(vehicle=vehicle, licence=licence).values_list("case_no", flat=True)[
            : SHOWN + 1
        ]
    )
    if numbers:
        shown = ", ".join(numbers[:SHOWN]) + (" …" if len(numbers) > SHOWN else "")
        raise BusinessRuleError.from_code("FINE_UNPAID_BLOCKS", cases=shown)
