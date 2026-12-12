"""Reads of the tag registry (X13.1)."""

import re
import uuid
from typing import Any

from django.db.models import Count, Exists, OuterRef, Prefetch, Q, QuerySet

from .enums import ReplacementStatus
from .models import ChipAllocation, ChipAllocationLine, ChipReplacement, Tag, TagBatch, TagEvent

_UUID = re.compile(r"^[0-9a-fA-F-]{32,36}$")


def _uuid_ok(value: str) -> bool:
    try:
        uuid.UUID(str(value))
    except ValueError:
        return False
    return True


def batches(*, q: str = "", status: str = "", kind: str = "") -> QuerySet[TagBatch]:
    rows = TagBatch.objects.annotate(
        tag_count=Count("tags"),
        personalised_count=Count("tags", filter=~Q(tags__status="BLANK")),
    ).order_by("-created_at", "batch_no")
    if q.strip():
        rows = rows.filter(Q(batch_no__icontains=q.strip()) | Q(supplier__icontains=q.strip()))
    if status:
        rows = rows.filter(status=status)
    if kind:
        rows = rows.filter(kind=kind)
    return rows


def tags(
    *, q: str = "", kind: str = "", status: str = "", batch: str = "", bound: str = ""
) -> QuerySet[Tag]:
    """``q`` finds a tag by its UID or EPC, its batch number, or the id of the chassis or plate it
    is bound to; ``bound`` is ``yes`` or ``no``."""
    rows = Tag.objects.select_related("batch")
    text = q.strip()
    if text:
        cond = Q(uid__icontains=text) | Q(epc__icontains=text) | Q(batch__batch_no__icontains=text)
        if _UUID.match(text) and _uuid_ok(text):
            cond |= Q(bound_id=text)
        rows = rows.filter(cond)
    if kind:
        rows = rows.filter(kind=kind)
    if status:
        rows = rows.filter(status=status)
    if batch:
        rows = rows.filter(batch_id=uuid.UUID(batch)) if _uuid_ok(batch) else rows.none()
    if bound == "yes":
        rows = rows.filter(bound_id__isnull=False)
    elif bound == "no":
        rows = rows.filter(bound_id__isnull=True)
    return rows


def events(
    *, tag: str = "", type: str = "", q: str = "", failed: bool = False
) -> QuerySet[TagEvent]:
    rows = TagEvent.objects.select_related("tag", "actor")
    if tag:
        rows = rows.filter(tag_id=tag) if _uuid_ok(tag) else rows.none()
    if type:
        rows = rows.filter(type=type)
    if q.strip():
        rows = rows.filter(Q(uid__icontains=q.strip()) | Q(reason__icontains=q.strip()))
    if failed:
        rows = rows.filter(type="VERIFY_FAIL")
    return rows


def event_params(params: Any) -> dict[str, Any]:
    return {
        "tag": params.get("tag") or "",
        "type": params.get("type") or "",
        "q": params.get("q") or "",
        "failed": params.get("failed") == "1",
    }


# ---------------------------------------------------------------- X13.2: chassis chips


def allocations(
    *, maker_id: Any = None, q: str = "", status: str = "", with_lines: bool = False
) -> QuerySet[ChipAllocation]:
    rows = ChipAllocation.objects.select_related("manufacturer", "approved_model").annotate(
        installed_count=Count("lines", filter=Q(lines__installed_at__isnull=False))
    )
    if with_lines:
        open_request = ChipReplacement.objects.filter(
            old_tag=OuterRef("tag"), status=ReplacementStatus.REQUESTED
        )
        lines = (
            ChipAllocationLine.objects.select_related("tag")
            .annotate(replacement_open=Exists(open_request))
            .order_by("chassis_no", "created_at")
        )
        rows = rows.prefetch_related(Prefetch("lines", queryset=lines))
    if maker_id is not None:
        rows = rows.filter(manufacturer_id=maker_id)
    if status:
        rows = rows.filter(status=status)
    if q.strip():
        rows = rows.filter(
            Q(allocation_no__icontains=q.strip())
            | Q(manufacturer__name_en__icontains=q.strip())
            | Q(manufacturer__name_bn__icontains=q.strip())
            | Q(lines__chassis_no__icontains=q.strip().upper())
        ).distinct()
    return rows.order_by("-created_at")


def replacements(*, maker_id: Any = None, status: str = "") -> QuerySet[ChipReplacement]:
    rows = ChipReplacement.objects.select_related(
        "old_tag", "new_tag", "line__allocation__manufacturer"
    )
    if maker_id is not None:
        rows = rows.filter(line__allocation__manufacturer_id=maker_id)
    if status:
        rows = rows.filter(status=status)
    return rows.order_by("-created_at")
