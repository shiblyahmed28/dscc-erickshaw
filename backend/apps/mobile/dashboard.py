"""``GET /mobile/dashboard/`` (M2.2): the officer's own day."""

from decimal import Decimal
from typing import Any

from django.db.models import Sum
from django.utils import timezone

from apps.enforcement.enums import CaseStatus
from apps.enforcement.models import EnfCase
from apps.ops.models import QrResolution

from . import case_list, scan

PERMISSIONS = (scan.PERMISSION, *case_list.PERMISSIONS)
RECENT = 3


def build(user: Any) -> dict[str, Any]:
    today = timezone.localdate()
    mine = case_list.queryset().filter(filed_by=user)
    todays = EnfCase.objects.filter(filed_by=user, filed_at__date=today).exclude(
        status=CaseStatus.WITHDRAWN
    )
    fines = todays.aggregate(total=Sum("fine_invoice__total"))["total"] or Decimal("0")
    return {
        "scans_today": QrResolution.objects.filter(user=user, at__date=today, result="OK").count(),
        "cases_today": todays.count(),
        "fines_today": f"{fines:.2f}",
        "recent_cases": [case_list.row(c) for c in mine.order_by("-filed_at")[:RECENT]],
    }
