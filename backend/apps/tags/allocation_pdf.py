"""The allocation sheet of chassis chips (X13.2): chip UID, chassis number, a QR per row, and the
two signatures of the hand-over (DSCC gives, the manufacturer signs for). No key and no tamper
secret is printed: a UID and a number are not secrets."""

from typing import Any

import segno
from django.utils import timezone

from apps.core import pdf
from apps.core.i18n import bn_digits
from apps.core.models import File

from .enums import AllocationStatus
from .models import ChipAllocation

_STATUS = {
    AllocationStatus.PREPARED: ("প্রস্তুত", "Prepared"),
    AllocationStatus.HANDED_OVER: ("হস্তান্তরিত", "Handed over"),
    AllocationStatus.RECEIVED: ("গ্রহণ করা হয়েছে", "Received"),
    AllocationStatus.CLOSED: ("বন্ধ", "Closed"),
}


def _qr(text: str) -> str:
    uri: str = segno.make(text, error="m").svg_data_uri(
        scale=3, border=1, dark="#000000", light="#ffffff", xmldecl=False
    )
    return uri


def _who(user: Any) -> str:
    if user is None:
        return ""
    return str(getattr(user, "full_name_en", "") or getattr(user, "email", "") or user)


def _when(value: Any) -> str:
    return timezone.localtime(value).strftime("%d %b %Y %H:%M") if value else ""


def render(allocation: ChipAllocation, *, actor: Any) -> File:
    maker = allocation.manufacturer
    model = allocation.approved_model
    rows = [
        {
            "uid": line.tag.uid,
            "chassis_no": line.chassis_no,
            "qr": _qr(f"{line.chassis_no}|{line.tag.uid}" if line.chassis_no else line.tag.uid),
        }
        for line in allocation.lines.select_related("tag").order_by("chassis_no", "created_at")
    ]
    bn, en = _STATUS[AllocationStatus(allocation.status)]
    context = {
        "allocation_no": allocation.allocation_no,
        "date_bn": bn_digits(timezone.localdate().strftime("%d-%m-%Y")),
        "maker_bn": maker.name_bn,
        "maker_en": maker.name_en,
        "model_name": model.model_name if model else "",
        "quantity": bn_digits(allocation.quantity),
        "numbers_by_dscc": allocation.numbers_by_dscc,
        "rows": rows,
        "handed_by": _who(allocation.handed_over_by),
        "handed_at": _when(allocation.handed_over_at),
        "received_by": _who(allocation.received_by),
        "received_at": _when(allocation.received_at),
        "status_bn": bn,
        "status_en": en,
    }
    return pdf.render(
        "pdf/chip_allocation.html",
        context,
        actor=actor,
        name=f"{allocation.allocation_no}.pdf",
        app="tags",
    )
