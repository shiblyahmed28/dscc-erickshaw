"""Timeline of a subject (vehicle, person, application): newest first, cursor by time.

``core`` cannot import the apps above it, so each app *registers* a source for the subjects it
knows (``register_timeline_source``) and ``build`` merges what the sources return. A source is a
function ``(subject_id, *, user, before, limit) -> list[TimelineItem]`` that must apply the
caller's scope itself and return nothing for a subject the caller may not see.

Items are built mostly from ``core_audit_log`` (``audit_items``), so every write path that audits
shows up here with no extra code; ``TITLES`` turns an (entity, action) pair into bn/en text.
"""

from collections.abc import Callable, Iterable
from datetime import datetime
from typing import Any, TypedDict

from .models import AuditLog

DEFAULT_LIMIT = 25
MAX_LIMIT = 50


class TimelineItem(TypedDict):
    at: datetime
    kind: str
    title_bn: str
    title_en: str
    actor: dict[str, str] | None
    link: str | None


Source = Callable[..., list[TimelineItem]]
_sources: dict[str, list[Source]] = {}

# (entity, action) -> (kind, title_bn, title_en); "*" matches any action of the entity
TITLES: dict[tuple[str, str], tuple[str, str, str]] = {
    ("fleet.vehicle", "CREATE"): ("vehicle", "যানবাহন নিবন্ধিত", "Vehicle recorded"),
    ("fleet.vehicle", "UPDATE"): ("vehicle", "যানবাহনের তথ্য হালনাগাদ", "Vehicle details updated"),
    ("fleet.vehicle_ownership", "CREATE"): ("owner", "মালিকানা শুরু", "Ownership started"),
    ("fleet.vehicle_ownership", "UPDATE"): ("owner", "মালিকানা শেষ", "Ownership ended"),
    ("fleet.vehicle_garage", "CREATE"): ("garage", "গ্যারেজ নির্ধারণ", "Garage assigned"),
    ("fleet.vehicle_garage", "UPDATE"): ("garage", "গ্যারেজ পরিবর্তন", "Garage changed"),
    ("fleet.driver_assignment", "CREATE"): ("driver", "চালক নিয়োগ", "Driver assigned"),
    ("fleet.driver_assignment", "UPDATE"): ("driver", "চালকের দায়িত্ব শেষ", "Driver assignment ended"),
    ("fleet.vehicle_photo", "*"): ("photo", "ছবি যোগ/পরিবর্তন", "Photo added or replaced"),
    ("person.person", "CREATE"): ("person", "ব্যক্তি নিবন্ধিত", "Person recorded"),
    ("person.person", "UPDATE"): ("person", "ব্যক্তির তথ্য হালনাগাদ", "Person details updated"),
    ("person.person", "VIEW_SENSITIVE"): ("person", "সম্পূর্ণ এনআইডি দেখা হয়েছে", "Full NID viewed"),
    ("person.owner_profile", "*"): ("owner", "মালিক প্রোফাইল হালনাগাদ", "Owner profile updated"),
    ("person.driver_profile", "*"): ("driver", "চালক প্রোফাইল হালনাগাদ", "Driver profile updated"),
    ("person.document", "*"): ("document", "নথি হালনাগাদ", "Document updated"),
    ("person.training_record", "*"): ("training", "প্রশিক্ষণ হালনাগাদ", "Training updated"),
    ("person.driver_card", "ISSUE"): ("card", "পরিচয়পত্র ইস্যু", "ID card issued"),
    ("workflow.application", "CREATE"): ("application", "আবেদন তৈরি", "Application created"),
    ("workflow.application", "SUBMIT"): ("application", "আবেদন জমা", "Application submitted"),
    ("workflow.application", "*"): ("application", "আবেদন হালনাগাদ", "Application updated"),
}


def register_timeline_source(subject_type: str, source: Source) -> None:
    """Add a source for ``subject_type`` (idempotent per function, so ``ready()`` may run twice)."""
    bucket = _sources.setdefault(subject_type, [])
    if source not in bucket:
        bucket.append(source)


def subject_types() -> list[str]:
    return sorted(_sources)


def _actor(row: AuditLog) -> dict[str, str] | None:
    user = row.actor_user
    if user is None:
        return None
    return {
        "id": str(user.pk),
        "name_bn": user.full_name_bn or user.full_name_en or user.email,
        "name_en": user.full_name_en or user.full_name_bn or user.email,
    }


def audit_items(
    pairs: Iterable[tuple[str, Iterable[Any]]],
    *,
    before: datetime | None,
    limit: int,
    link: str | None = None,
    skip_actions: Iterable[str] = ("LOGIN", "LOGOUT"),
) -> list[TimelineItem]:
    """Items from audit rows of ``(entity, ids)`` pairs, newest first (at most ``limit``)."""
    from django.db.models import Q

    cond = Q()
    for entity, ids in pairs:
        id_list = [str(i) for i in ids]
        if id_list:
            cond |= Q(entity=entity, entity_id__in=id_list)
    if not cond:
        return []
    rows = AuditLog.objects.filter(cond).exclude(action__in=list(skip_actions))
    if before is not None:
        rows = rows.filter(at__lt=before)
    out: list[TimelineItem] = []
    for row in rows.select_related("actor_user").order_by("-at", "-id")[:limit]:
        kind, bn, en = TITLES.get(
            (row.entity, row.action),
            TITLES.get((row.entity, "*"), ("event", row.entity, f"{row.entity} {row.action}")),
        )
        out.append(
            {
                "at": row.at,
                "kind": kind,
                "title_bn": bn,
                "title_en": en,
                "actor": _actor(row),
                "link": link,
            }
        )
    return out


def build(
    subject_type: str,
    subject_id: Any,
    *,
    user: Any,
    before: datetime | None = None,
    limit: int = DEFAULT_LIMIT,
) -> dict[str, Any]:
    """``{"items": [...], "next_before": <iso>|None}``: merged, newest first, cursor by ``at``."""
    limit = max(1, min(limit, MAX_LIMIT))
    items: list[TimelineItem] = []
    for source in _sources.get(subject_type, []):
        items.extend(source(subject_id, user=user, before=before, limit=limit + 1))
    items.sort(key=lambda i: i["at"], reverse=True)
    page, rest = items[:limit], items[limit:]
    return {
        "items": page,
        "next_before": page[-1]["at"].isoformat() if page and rest else None,
    }
