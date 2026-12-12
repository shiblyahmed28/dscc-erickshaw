"""X13.5: the four reports of the smart plates and chassis chips (read side only).

1. **Chips** per manufacturer and model, against the model's quota: how many were allocated,
   handed over and installed, and how many have shown a genuine answer since.
2. **Plates** per zone: registrations, plates ordered, bound and fitted, and the old plates that
   remain (a registration with no chipped plate).
3. **Alarms** over time by zone: plate and chip mismatches, cloned or tampered tags, blocked tags.
4. **Readers**: what each reader read and what its reads raised on the watch list.

Each function takes the caller and the report's filters and returns ``(rows, totals)``. The
caller's scope decides which rows exist (rule 3). A row never carries a key, a MAC, a NID or a
reader credential: a UID, a registration number and counts only.
"""

from collections import defaultdict
from datetime import date
from typing import Any
from uuid import UUID

from django.db.models import Count, Exists, OuterRef, Q
from django.utils import timezone

from apps.core.models import EventLog
from apps.core.permissions import is_super_admin, user_has_permission
from apps.fleet.enums import LIVE_REGISTRATION_STATUSES

from .enums import PlateOrderStatus, WatchStatus
from .models import ChipAllocationLine, PlateOrder, Reader, ReaderRead, Tag, TagEvent

ALARM_CODES = ("plate.mismatch", "chassis.chip_mismatch", "tag.clone_suspected", "tag.tamper_open")


def _scope_permission(user: Any, *codes: str) -> str:
    return next((c for c in codes if user_has_permission(user, c)), codes[0])


# ------------------------------------------------------------------ 1. chips against the quota


def chips_by_model(user: Any, f: Any) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    from apps.manufacturing import selectors as manufacturing
    from apps.reports.datasets import _makers_of

    makers = _makers_of(user, {})
    if not makers.exists():
        return [], {}
    verified = TagEvent.objects.filter(tag_id=OuterRef("tag_id"), authentic=True)
    counts = {
        (str(row["allocation__manufacturer_id"]), str(row["allocation__approved_model_id"])): row
        for row in ChipAllocationLine.objects.filter(allocation__manufacturer__in=makers)
        .values("allocation__manufacturer_id", "allocation__approved_model_id")
        .annotate(
            allocated=Count("pk"),
            handed_over=Count("pk", filter=~Q(allocation__status="PREPARED")),
            installed=Count("pk", filter=Q(installed_at__isnull=False)),
            verified=Count("pk", filter=Exists(verified)),
        )
    }
    rows = []
    for row in manufacturing.model_production(makers):
        c: dict[str, Any] = dict(counts.get((row["manufacturer_id"], row["model_id"])) or {})
        allocated = c.get("allocated", 0)
        installed = c.get("installed", 0)
        rows.append(
            {
                "manufacturer_code": row["manufacturer_code"],
                "manufacturer_name_bn": row["manufacturer_name_bn"],
                "manufacturer_name_en": row["manufacturer_name_en"],
                "model_name": row["model_name"],
                "quota_total": row["quota_total"] if row["quota_total"] is not None else "",
                "chips_allocated": allocated,
                "chips_handed_over": c.get("handed_over", 0),
                "chips_installed": installed,
                "chips_verified": c.get("verified", 0),
                "chips_waiting": allocated - installed,
            }
        )
    totals = {
        key: sum(int(r[key] or 0) for r in rows)
        for key in ("chips_allocated", "chips_installed", "chips_verified", "chips_waiting")
    }
    return rows, {**totals, "row_count": len(rows)}


# ------------------------------------------------------------------ 2. plates and old plates


def plates_by_zone(user: Any, f: Any) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    from apps.reports.datasets import _scoped_registrations

    from . import plates

    scope = _scope_permission(user, "report.operations", "tags.view")
    registrations = _scoped_registrations(user, scope)
    if f.op_zones:
        registrations = registrations.filter(op_zone_id__in=f.op_zones)
    live = registrations.filter(status__in=LIVE_REGISTRATION_STATUSES)
    orders = PlateOrder.objects.filter(registration__in=live).exclude(
        status=PlateOrderStatus.CANCELLED
    )
    old = plates.old_plates().filter(pk__in=live.values("pk"))
    due = plates.old_plates(overdue_only=True).filter(pk__in=live.values("pk"))

    def per_zone(qs: Any, field: str) -> dict[Any, int]:
        return {r[field]: r["n"] for r in qs.values(field).annotate(n=Count("pk"))}

    live_n = per_zone(live, "op_zone_id")
    ordered_n = per_zone(orders.filter(status=PlateOrderStatus.ORDERED), "registration__op_zone_id")
    bound_n = per_zone(orders.filter(status=PlateOrderStatus.BOUND), "registration__op_zone_id")
    fitted_n = per_zone(orders.filter(status=PlateOrderStatus.FITTED), "registration__op_zone_id")
    old_n = per_zone(old, "op_zone_id")
    due_n = per_zone(due, "op_zone_id")
    zones = dict(live.values_list("op_zone_id", "op_zone__code"))
    rows = [
        {
            "zone": code,
            "registrations": live_n.get(zid, 0),
            "plates_ordered": ordered_n.get(zid, 0),
            "plates_bound": bound_n.get(zid, 0),
            "plates_fitted": fitted_n.get(zid, 0),
            "old_plates": old_n.get(zid, 0),
            "old_plates_due": due_n.get(zid, 0),
        }
        for zid, code in sorted(zones.items(), key=lambda kv: kv[1] or "")
    ]
    keys = ("registrations", "plates_ordered", "plates_bound", "plates_fitted", "old_plates")
    return rows, {**{k: sum(r[k] for r in rows) for k in keys}, "row_count": len(rows)}


# ------------------------------------------------------------------ 3. alarms over time


def _zone_codes_of_tags(tags: Any) -> dict[str, str]:
    """Zone code per tag UID: a plate tag's registration, a body tag's live registration and a
    chassis chip's registration (audit X13: a cloned or tampered tag names only its UID, so the
    zone is found through what the tag is bound to). A tag bound to nothing has no zone."""
    from apps.fleet.models import Registration

    plate_ids = {t.bound_id for t in tags if t.bound_type == "PLATE" and t.bound_id}
    body_ids = {t.bound_id for t in tags if t.bound_type == "BODY" and t.bound_id}
    chassis_ids = {t.bound_id for t in tags if t.bound_type == "CHASSIS" and t.bound_id}
    by_plate = dict(
        Registration.objects.filter(pk__in=plate_ids).values_list("pk", "op_zone__code")
    )
    by_body = dict(
        Registration.objects.filter(
            vehicle_id__in=body_ids, status__in=LIVE_REGISTRATION_STATUSES
        ).values_list("vehicle_id", "op_zone__code")
    )
    by_chassis = dict(
        Registration.objects.filter(vehicle__chassis_master_id__in=chassis_ids).values_list(
            "vehicle__chassis_master_id", "op_zone__code"
        )
    )
    table = {"PLATE": by_plate, "BODY": by_body, "CHASSIS": by_chassis}
    return {t.uid: table.get(t.bound_type, {}).get(t.bound_id) or "" for t in tags if t.bound_id}


def alarms_by_zone(user: Any, f: Any) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """One row per (day, zone). A mismatch or an alarm is found in the event log (the same
    events that notify people); a blocked tag is a ``BLOCK`` tag event. The zone is the
    registration's (a plate) or the chassis's registration (a chip); unknown when neither."""
    from apps.fleet.models import Registration
    from apps.reports.datasets import _scope_zone_ids

    scope = _scope_permission(user, "report.operations", "tags.view")
    allowed = _scope_zone_ids(user, scope)  # None = every zone
    if allowed is not None and not allowed:
        return [], {}
    logs = EventLog.objects.filter(
        code__in=ALARM_CODES, at__gte=f.start_dt, at__lt=f.end_dt
    ).values("code", "payload", "at")
    reg_ids = {
        str(p["payload"].get("registration")) for p in logs if p["payload"].get("registration")
    }
    zone_of_reg = {
        str(r["pk"]): r["op_zone__code"]
        for r in Registration.objects.filter(pk__in=reg_ids).values("pk", "op_zone__code")
    }
    chassis_ids = {str(p["payload"].get("chassis")) for p in logs if p["payload"].get("chassis")}
    zone_of_chassis = {
        str(r["vehicle__chassis_master_id"]): r["op_zone__code"]
        for r in Registration.objects.filter(
            vehicle__chassis_master_id__in=[UUID(c) for c in chassis_ids]
        ).values("vehicle__chassis_master_id", "op_zone__code")
    }

    uids = {str(p["payload"].get("uid")) for p in logs if p["payload"].get("uid")}
    zone_of_uid = _zone_codes_of_tags(list(Tag.objects.filter(uid__in=uids)))

    cells: dict[tuple[date, str], dict[str, int]] = defaultdict(lambda: defaultdict(int))
    column = {
        "plate.mismatch": "plate_mismatches",
        "chassis.chip_mismatch": "chip_mismatches",
        "tag.clone_suspected": "clone_suspected",
        "tag.tamper_open": "tamper_open",
    }
    for log in logs:
        body = log["payload"]
        if body.get("registration"):
            zone = zone_of_reg.get(str(body.get("registration")), "")
        elif body.get("chassis"):
            zone = zone_of_chassis.get(str(body.get("chassis")), "")
        else:
            zone = zone_of_uid.get(str(body.get("uid")), "")
        cells[(timezone.localtime(log["at"]).date(), zone)][column[log["code"]]] += 1
    blocks = list(
        TagEvent.objects.filter(type="BLOCK", at__gte=f.start_dt, at__lt=f.end_dt).select_related(
            "tag"
        )
    )
    zone_of_blocked = _zone_codes_of_tags([ev.tag for ev in blocks if ev.tag is not None])
    for ev in blocks:
        zone = zone_of_blocked.get(ev.tag.uid, "") if ev.tag is not None else ""
        cells[(timezone.localtime(ev.at).date(), zone)]["tags_blocked"] += 1
    rows = []
    for (day, zone), n in sorted(cells.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        if allowed is not None and zone == "":
            continue  # a scoped officer sees the alarms of their own zones only
        rows.append(
            {
                "day": day.isoformat(),
                "zone": zone,
                "plate_mismatches": n["plate_mismatches"],
                "chip_mismatches": n["chip_mismatches"],
                "clone_suspected": n["clone_suspected"],
                "tamper_open": n["tamper_open"],
                "tags_blocked": n["tags_blocked"],
            }
        )
    if allowed is not None:
        codes = set(
            Registration.objects.filter(op_zone_id__in=[UUID(z) for z in allowed]).values_list(
                "op_zone__code", flat=True
            )
        )
        rows = [r for r in rows if r["zone"] in codes]
    keys = ("plate_mismatches", "chip_mismatches", "clone_suspected", "tamper_open", "tags_blocked")
    return rows, {**{k: sum(r[k] for r in rows) for k in keys}, "row_count": len(rows)}


# ------------------------------------------------------------------ 4. readers and watch events


def readers_activity(user: Any, f: Any) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """One row per reader the caller's organisation owns (the super administrator sees all):
    its reads in the period and the watch events they raised, by their state. The watch events
    are counted inside the caller's own area."""
    from . import watch

    readers = Reader.objects.select_related("organisation").order_by("code")
    if not is_super_admin(user):
        organisation = getattr(user, "organisation_id", None)
        readers = readers.filter(organisation_id=organisation) if organisation else readers.none()
    reads = ReaderRead.objects.filter(read_at__gte=f.start_dt, read_at__lt=f.end_dt)
    read_n = {
        r["reader_id"]: r
        for r in reads.values("reader_id").annotate(
            n=Count("pk"), proven=Count("pk", filter=Q(authenticated=True))
        )
    }
    events = watch.scoped_events(user).filter(
        first_seen_at__gte=f.start_dt, first_seen_at__lt=f.end_dt
    )
    ev_n = {
        r["reader_id"]: r
        for r in events.values("reader_id").annotate(
            n=Count("pk"),
            open=Count("pk", filter=Q(status__in=(WatchStatus.NEW, WatchStatus.ACKNOWLEDGED))),
            cases=Count("pk", filter=Q(status=WatchStatus.CASE_OPENED)),
            dismissed=Count("pk", filter=Q(status=WatchStatus.DISMISSED)),
        )
    }
    rows = []
    for rd in readers:
        r: dict[str, Any] = dict(read_n.get(rd.pk) or {})
        e: dict[str, Any] = dict(ev_n.get(rd.pk) or {})
        rows.append(
            {
                "reader_code": rd.code,
                "reader_name": rd.name,
                "reader_kind": rd.kind,
                "reader_status": rd.status,
                "last_seen_at": rd.last_seen_at.isoformat() if rd.last_seen_at else "",
                "reads": r.get("n", 0),
                "proven_reads": r.get("proven", 0),
                "watch_events": e.get("n", 0),
                "watch_open": e.get("open", 0),
                "watch_cases": e.get("cases", 0),
                "watch_dismissed": e.get("dismissed", 0),
            }
        )
    keys = ("reads", "proven_reads", "watch_events", "watch_open", "watch_cases", "watch_dismissed")
    return rows, {**{k: sum(r[k] for r in rows) for k in keys}, "row_count": len(rows)}


__all__ = ["alarms_by_zone", "chips_by_model", "plates_by_zone", "readers_activity"]
