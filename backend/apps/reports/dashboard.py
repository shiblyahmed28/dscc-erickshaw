# ruff: noqa: E501
"""Dashboard-only reads (P5.2): the activity feed, the application pipeline and the zone page.
They use the same filters, scope and definitions as ``selectors``."""

from typing import Any

from django.db.models import Count, Q
from django.utils import timezone

from apps.core.models import EventLog
from apps.finance import selectors as finance_selectors
from apps.finance.models import Invoice
from apps.fleet import selectors as fleet_selectors
from apps.fleet.models import Registration, VehicleGarage
from apps.geo.models import Garage, OpZone, Ward
from apps.workflow.enums import ISSUED_STATES, OPEN_TASK_STATUSES
from apps.workflow.models import Application, ApprovalPolicy, ApprovalStep, ApprovalTask

from . import selectors
from .filters import Filters
from .scope import DASHBOARD, zone_scope

# ------------------------------------------------------------------ activity feed

FEED_CODES = (
    "scan.recorded",
    "nid_limit.flagged",
    "task.sla_breached",
    "issuance.failed",
    "invoice.paid",
    "registration.issued",
    "renewal.overdue",
)
BATCH = 100


def _zones_of(events: list[EventLog]) -> dict[int, tuple[str | None, dict[str, Any]]]:
    """For each event its zone id (or None) and the facts a title needs, with bulk lookups."""
    reg_ids = {
        str(e.payload["registration_id"]) for e in events if e.payload.get("registration_id")
    }
    app_ids = {str(e.payload["application_id"]) for e in events if e.payload.get("application_id")}
    inv_ids = {str(e.payload["invoice_id"]) for e in events if e.payload.get("invoice_id")}
    invoices = {
        str(i.pk): i
        for i in Invoice.objects.filter(pk__in=inv_ids).select_related(
            "registration", "application"
        )
    }
    for i in invoices.values():
        if i.registration_id:
            reg_ids.add(str(i.registration_id))
        if i.application_id:
            app_ids.add(str(i.application_id))
    regs = {str(r.pk): r for r in Registration.objects.filter(pk__in=reg_ids)}
    apps = {str(a.pk): a for a in Application.objects.filter(pk__in=app_ids)}
    out: dict[int, tuple[str | None, dict[str, Any]]] = {}
    for e in events:
        p = e.payload
        reg = regs.get(str(p.get("registration_id") or ""))
        app = apps.get(str(p.get("application_id") or ""))
        inv = invoices.get(str(p.get("invoice_id") or ""))
        if inv is not None:
            reg = reg or regs.get(str(inv.registration_id or ""))
            app = app or apps.get(str(inv.application_id or ""))
        zone = reg.op_zone_id if reg else (app.op_zone_id if app else None)
        out[e.pk] = (
            str(zone) if zone else None,
            {
                "registration_no": reg.registration_no if reg else "",
                "vehicle_id": str(reg.vehicle_id) if reg else "",
                "application_no": app.application_no if app else "",
                "application_id": str(app.pk) if app else "",
                "invoice_no": inv.invoice_no if inv else "",
            },
        )
    return out


def _describe(e: EventLog, facts: dict[str, Any]) -> dict[str, Any] | None:
    """Severity, bilingual title and link of one event (None = not worth showing)."""
    reg, app, inv = facts["registration_no"], facts["application_no"], facts["invoice_no"]
    link = (
        f"/vehicles/{facts['vehicle_id']}"
        if facts["vehicle_id"]
        else f"/applications/{facts['application_id']}"
        if facts["application_id"]
        else ""
    )
    p = e.payload
    subject = {
        "invoice.paid": inv,
        "registration.issued": reg,
        "renewal.overdue": reg,
        "scan.recorded": reg,
        "nid_limit.flagged": app,
        "task.sla_breached": app,
        "issuance.failed": app,
    }.get(e.code, "x")
    if not subject:  # the invoice, registration or application is gone: nothing to show
        return None
    if e.code == "scan.recorded":
        if p.get("result") == "OUT_OF_ZONE":
            return {
                "severity": "alert",
                "bn": f"অঞ্চলের বাইরে স্ক্যান: {reg}",
                "en": f"Out-of-zone scan: {reg}",
                "link": link,
            }
        if p.get("result") == "REVOKED_QR":
            return {
                "severity": "alert",
                "bn": f"বাতিল QR স্ক্যান: {reg}",
                "en": f"Revoked QR scanned: {reg}",
                "link": link,
            }
        if p.get("on_restricted_road"):
            return {
                "severity": "alert",
                "bn": f"সীমাবদ্ধ সড়কে স্ক্যান: {reg}",
                "en": f"Scan on a restricted road: {reg}",
                "link": link,
            }
        return None
    if e.code == "nid_limit.flagged":
        return {
            "severity": "alert",
            "bn": f"এনআইডি সীমা ছাড়িয়েছে: {app}",
            "en": f"NID limit exceeded: {app}",
            "link": link,
        }
    if e.code == "task.sla_breached":
        return {
            "severity": "alert",
            "bn": f"সময়সীমা অতিক্রান্ত: {app}",
            "en": f"Deadline missed: {app}",
            "link": link,
        }
    if e.code == "issuance.failed":
        return {
            "severity": "alert",
            "bn": f"নিবন্ধন ইস্যু ব্যর্থ: {app}",
            "en": f"Issuance failed: {app}",
            "link": link,
        }
    if e.code == "renewal.overdue":
        return {
            "severity": "alert",
            "bn": f"নবায়ন মেয়াদোত্তীর্ণ: {reg}",
            "en": f"Renewal overdue: {reg}",
            "link": link,
        }
    if e.code == "invoice.paid":
        return {"severity": "info", "bn": f"পরিশোধ: {inv}", "en": f"Payment: {inv}", "link": link}
    if e.code == "registration.issued":
        return {
            "severity": "info",
            "bn": f"নিবন্ধন ইস্যু: {reg}",
            "en": f"Registration issued: {reg}",
            "link": link,
        }
    return None


def activity(
    user: Any, f: Filters, *, before: int | None = None, limit: int = 20
) -> dict[str, Any]:
    """Recent events the user may see, newest first (cursor = the last id seen)."""
    allowed = zone_scope(user)
    wanted = {z for z in f.op_zones}
    codes = [c for c in FEED_CODES if c != "invoice.paid" or selectors.can_see_revenue(user)]
    rows: list[dict[str, Any]] = []
    cursor = before
    exhausted = False
    for _ in range(8):  # keep reading batches until a page is full (scope may drop many)
        qs = EventLog.objects.filter(code__in=codes).order_by("-id")
        if cursor is not None:
            qs = qs.filter(id__lt=cursor)
        batch = list(qs[:BATCH])
        if not batch:
            exhausted = True
            break
        cursor = batch[-1].pk
        facts = _zones_of(batch)
        # the Police organisation sees only the Government treasury's payments (W3.1)
        paid_ids = {
            str(e.payload["invoice_id"])
            for e in batch
            if e.code == "invoice.paid" and e.payload.get("invoice_id")
        }
        shown = {
            str(pk)
            for pk in finance_selectors.payee_scope(
                user, Invoice.objects.filter(pk__in=paid_ids)
            ).values_list("pk", flat=True)
        }
        for e in batch:
            if e.code == "invoice.paid" and str(e.payload.get("invoice_id")) not in shown:
                continue
            zone, info = facts[e.pk]
            if allowed is not None and (zone is None or zone not in allowed):
                continue
            if wanted and zone not in wanted:
                continue
            described = _describe(e, info)
            if described is None:
                continue
            rows.append(
                {
                    "id": e.pk,
                    "at": e.at,
                    "code": e.code,
                    "severity": described["severity"],
                    "title_bn": described["bn"],
                    "title_en": described["en"],
                    "link": described["link"],
                }
            )
            if len(rows) >= limit:
                break
        if len(rows) >= limit:
            break
    next_cursor = rows[-1]["id"] if rows and not exhausted else None
    return {"results": rows, "next": next_cursor, "asof": timezone.now().isoformat()}


# ------------------------------------------------------------------ pipeline


def pipeline(user: Any, f: Filters, service: str = "") -> dict[str, Any]:
    """Applications submitted in the period and how far they got: documents verified (reviewer
    step approved), inspected (inspector), countersigned (Traffic Division), issued."""
    apps = selectors.application_qs(user, f).filter(
        type__in=("NEW", "REGULARISE"), submitted_at__gte=f.start_dt, submitted_at__lt=f.end_dt
    )

    def through(role: str) -> int:
        done = ApprovalTask.objects.filter(status="APPROVED", step__role__code=role)
        return apps.filter(pk__in=done.values("application_id")).count()

    stages = [
        ("submitted", apps.count()),
        ("documents_verified", through("officer")),
        ("inspected", through("police_inspector")),
        ("countersigned", through("police_countersigner")),
        ("issued", apps.filter(state__in=ISSUED_STATES).count()),
    ]
    return {
        "asof": timezone.now().isoformat(),
        "filters": f.as_dict(),
        "stages": [{"stage": s, "count": c} for s, c in stages],
        "note": "Counts follow the default approval policy (reviewer, inspector, traffic countersigner).",
        **transit(user, f, service),
    }


def transit(user: Any, f: Filters, service: str) -> dict[str, Any]:
    """The transit line of one service (X12.5): the steps of its all-zones policy, the open tasks
    waiting at each (applications in the user's scope) and the mean days they have waited.
    ``services`` lists every service with an active policy and its open tasks, so the screen can
    offer the ones that have work."""
    today = timezone.localdate()
    pending = ApprovalTask.objects.filter(
        status__in=OPEN_TASK_STATUSES, application__in=selectors.application_qs(user, f)
    )
    open_by_type = dict(
        pending.values_list("application__type")
        .annotate(n=Count("pk"))
        .values_list("application__type", "n")
    )
    types = list(
        ApprovalPolicy.objects.filter(is_active=True, op_zone__isnull=True)
        .order_by("application_type")
        .values_list("application_type", flat=True)
        .distinct()
    )
    services: list[dict[str, Any]] = [{"code": t, "open": open_by_type.get(t, 0)} for t in types]
    chosen = service if service in types else ""
    if not chosen and services:
        chosen = str(max(services, key=lambda s: int(s["open"]))["code"])
    if not chosen:
        return {"services": services, "service": "", "steps": []}
    names: dict[int, tuple[str, str]] = {}
    for step in ApprovalStep.objects.filter(
        policy__application_type=chosen, policy__is_active=True, policy__op_zone__isnull=True
    ).order_by("step_no", "created_at"):
        names.setdefault(step.step_no, (step.name_bn, step.name_en))
    waiting: dict[int, list[int]] = {}
    for no, bn, en, since in pending.filter(application__type=chosen).values_list(
        "step__step_no", "step__name_bn", "step__name_en", "activated_on"
    ):
        names.setdefault(no, (bn, en))  # a zone policy's step the all-zones one does not have
        waiting.setdefault(no, []).append(max(0, (today - since).days))
    steps: list[dict[str, Any]] = []
    for no in sorted(names):
        days = waiting.get(no, [])
        steps.append(
            {
                "step_no": no,
                "name_bn": names[no][0],
                "name_en": names[no][1],
                "count": len(days),
                "avg_wait_days": round(sum(days) / len(days), 1) if days else 0,
            }
        )
    busiest = max(steps, key=lambda s: int(s["count"]), default=None)
    for s in steps:
        s["busiest"] = bool(busiest and busiest["count"] > 0 and s is busiest)
    return {"services": services, "service": chosen, "steps": steps}


# ------------------------------------------------------------------ zone page


def zone_page(user: Any, zone: OpZone, f: Filters) -> dict[str, Any]:
    """KPIs of one zone plus its ward table and top garages."""
    zf = Filters(
        op_zones=(str(zone.pk),),
        wards=f.wards,
        capacity=f.capacity,
        period=f.period,
        start=f.start,
        end=f.end,
    )
    status = selectors.status_qs(user, zf)
    per_ward: dict[str, dict[str, Any]] = {
        str(r["ward_id"]): dict(r)
        for r in status.exclude(ward_id__isnull=True)
        .values("ward_id")
        .annotate(
            registered=Count("registration_id"),
            eligible=Count("registration_id", filter=Q(legally_eligible=True)),
        )
    }
    observed = selectors.observed_registrations(user, zf)
    obs_per_ward = {
        str(r["ward_id"]): r["n"]
        for r in status.filter(registration_id__in=observed)
        .exclude(ward_id__isnull=True)
        .values("ward_id")
        .annotate(n=Count("registration_id"))
    }
    garages = {
        str(r["ward_id"]): r["n"]
        for r in Garage.objects.filter(ward__op_zone=zone, status="APPROVED")
        .values("ward_id")
        .annotate(n=Count("id"))
    }
    wards = [
        {
            "ward_id": str(w.pk),
            "number": w.number,
            "name_bn": w.name_bn,
            "name_en": w.name_en,
            "registered": per_ward.get(str(w.pk), {}).get("registered", 0),
            "eligible": per_ward.get(str(w.pk), {}).get("eligible", 0),
            "observed": obs_per_ward.get(str(w.pk), 0),
            "garages": garages.get(str(w.pk), 0),
        }
        for w in Ward.objects.filter(op_zone=zone).order_by("number")
    ]
    visible = fleet_selectors.scope_vehicles(user, permission=DASHBOARD).values("pk")
    top = (
        VehicleGarage.objects.filter(
            is_primary=True,
            period__contains=timezone.localdate(),
            vehicle__op_zone=zone,
            vehicle__in=visible,
        )
        .values(
            "garage_id",
            "garage__garage_no",
            "garage__name_bn",
            "garage__name_en",
            "garage__ward__number",
        )
        .annotate(vehicles=Count("vehicle_id"))
        .order_by("-vehicles", "garage__garage_no")[:5]
    )
    return {
        "zone": {
            "id": str(zone.pk),
            "code": zone.code,
            "name_bn": zone.name_bn,
            "name_en": zone.name_en,
            "colour_hex": zone.colour_hex,
            "quota": zone.quota,
        },
        "kpis": selectors.kpis(user, zf),
        "wards": wards,
        "top_garages": [
            {
                "garage_id": str(g["garage_id"]),
                "garage_no": g["garage__garage_no"],
                "name_bn": g["garage__name_bn"],
                "name_en": g["garage__name_en"],
                "ward_number": g["garage__ward__number"],
                "vehicles": g["vehicles"],
            }
            for g in top
        ],
    }
