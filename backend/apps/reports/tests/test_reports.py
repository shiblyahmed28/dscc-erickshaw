# ruff: noqa: F811, E501
"""P5.1: Q1-Q13 on a hand-built fleet, filters and periods, scope, drill-downs, the SQL/Python
eligibility parity, the KPI materialised view, the cache and the endpoints' permissions."""

from datetime import date, timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.compliance import eligibility
from apps.core import events, rules
from apps.core.models import RegulatoryRule
from apps.iam.enums import ScopeType
from apps.ops import services as scans
from apps.ops.tests.conftest import IN_OTHER_ZONE, IN_ZONE
from apps.reports import cache, filters, selectors, services
from apps.reports.models import KpiDaily, VehicleStatus
from apps.reports.tests.conftest import _seeds, fleet, make_certificate, make_registration  # noqa: F401
from apps.workflow.models import Application
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import object_store  # noqa: F401

pytestmark = pytest.mark.django_db
R = "/api/v1/reports/"


def api(user=None) -> APIClient:
    c = APIClient()
    if user is not None:
        c.force_authenticate(user)
    return c


def f(**params):
    return filters.parse({"period": "today", **params})


@pytest.fixture
def admin(person):
    return person("super_admin", scope=ScopeType.ALL)


@pytest.fixture
def full(fleet):
    """The fleet plus scans, applications and a lowered NID limit."""
    now = timezone.now()
    RegulatoryRule.objects.filter(code="MAX_REG_PER_NID", effective_to__isnull=True).update(
        value={"limit": 2, "mode": "WARN"}
    )
    rules.bump_version()
    actor = fleet.actor
    scans.record_scan(actor=actor, registration=fleet.r1, lon=IN_ZONE[0], lat=IN_ZONE[1])
    scans.record_scan(actor=actor, registration=fleet.r2, lon=IN_ZONE[0], lat=IN_ZONE[1])
    scans.record_scan(actor=actor, registration=fleet.r6, lon=IN_ZONE[0], lat=IN_ZONE[1])  # B in A

    def app(n, zone, state, *, sla_days, decided=False):
        return Application.objects.create(
            application_no=f"APP-R-{n}", type="NEW", state=state, op_zone=zone,
            submitted_at=now, sla_due_on=date.today() + timedelta(days=sla_days),
            decided_at=now if decided else None, applicant_person=fleet.o1,
        )  # fmt: skip

    # W5.1 statuses: two just submitted (waiting for the fitness fee), one with the DSCC
    # verification officer, one approved
    app(1, fleet.a, "FITNESS_FEE_DUE", sla_days=-3)
    app(2, fleet.a, "FITNESS_FEE_DUE", sla_days=5)
    app(3, fleet.b, "UNDER_DSCC_VERIFICATION", sla_days=-1)
    app(4, fleet.a, "REGISTERED", sla_days=5, decided=True)
    app(5, fleet.b, "REJECTED", sla_days=5, decided=True)
    cache.invalidate()
    return fleet


# ------------------------------------------------------------------ Q1 - Q13


def answers(user, **params):
    return selectors.answer_questions(user, f(**params))["answers"]


def test_q1_q2_registered_and_eligible(full, admin):
    a = answers(admin)
    assert (
        a["Q1"]["value"] == 6 and a["Q2"]["value"] == 2 and a["Q2"]["detail"]["not_eligible"] == 4
    )
    for q in a.values():
        assert q["definition_bn"] and q["definition_en"] and q["source"]


def test_q3_per_zone_and_ward(full, admin):
    by_zone = {z["code"]: z for z in answers(admin)["Q3"]["detail"]["zones"]}
    assert by_zone[full.a.code]["registered"] == 3 and by_zone[full.a.code]["eligible"] == 1
    assert by_zone[full.b.code]["registered"] == 3 and by_zone[full.b.code]["eligible"] == 1


def test_q4_every_registered_vehicle_has_its_current_owner(full, admin):
    q4 = answers(admin)["Q4"]
    assert q4["value"] == 6 and q4["detail"]["drilldown"] == "registered"
    rows = selectors.rows("registered", list(selectors.drilldown(admin, "registered", f())))
    assert {r["owner_name_en"] for r in rows} == {"OWNER"} and len(rows) == 6


def test_q5_vehicles_per_owner_flags_owners_over_the_limit(full, admin):
    q5 = answers(admin)["Q5"]
    assert (
        q5["value"] == 2 and q5["detail"]["limit"] == 2 and q5["detail"]["distribution"] == {"3": 2}
    )


def test_q6_current_drivers(full, admin):
    q6 = answers(admin)["Q6"]
    assert q6["value"] == 0 and q6["detail"]["vehicles_without_driver"] == 6


def test_q7_overdue_and_arrears(full, admin):
    q7 = answers(admin)["Q7"]
    assert q7["value"] == 1 and q7["detail"]["arrears"] == "5750.00"


def test_q8_expired_or_missing_fitness(full, admin):
    assert answers(admin)["Q8"]["value"] == 1  # r2 only


def test_q9_scans_outside_the_zone(full, admin):
    q9 = answers(admin)["Q9"]
    assert (
        q9["value"] == 1
        and q9["detail"]["vehicles"] == 1
        and q9["detail"]["on_restricted_road"] == 0
    )


def test_q10_suspended_now_and_no_cases_yet(full, admin):
    q10 = answers(admin)["Q10"]
    assert q10["value"] == 1 and q10["detail"]["penalised"] is None


def test_q11_revenue_is_read_from_payments_and_not_labelled_interim(full, admin):
    q11 = answers(admin)["Q11"]
    assert q11["value"] == "5750.00" and "interim" not in q11["detail"]  # W3.2
    assert q11["detail"]["by_fee"] == {"FITNESS": "1150.00", "RENEW_2P": "4600.00"}
    assert q11["detail"]["by_channel"] == {"MOCK": "1150.00", "COUNTER": "4600.00"}
    assert q11["detail"]["by_zone"] == {str(full.a.pk): "1150.00", str(full.b.pk): "4600.00"}
    assert "payments" in q11["detail"]["source"]["en"].lower()


def test_q12_highest_concentration(full, admin):
    q12 = answers(admin)["Q12"]["detail"]
    assert {z["registered"] for z in q12["top_zones"]} == {3}
    assert q12["scans_by_zone"][str(full.a.pk)] == 2 and q12["scans_by_zone"][str(full.b.pk)] == 1


def test_q13_observed_active_and_tracked_are_separate_labelled_numbers(full, admin):
    q13 = answers(admin)["Q13"]["detail"]
    assert q13["observed"]["value"] == 3 and q13["observed"]["window_hours"] == 2
    assert q13["active"]["value"] == 3 and q13["active"]["window_days"] == 7
    assert q13["tracked"]["value"] is None and q13["tracked"]["label_en"] == "GPS not enabled"
    # a scan older than the observed window but inside the active window
    old = timezone.now() - timedelta(hours=5)
    scans.record_scan(
        actor=full.actor,
        registration=full.r4,
        lon=IN_OTHER_ZONE[0],
        lat=IN_OTHER_ZONE[1],
        scanned_at=old,
    )
    q13 = answers(admin)["Q13"]["detail"]
    assert q13["observed"]["value"] == 3 and q13["active"]["value"] == 4


# ------------------------------------------------------------------ filters, periods, scope


def test_zone_ward_and_capacity_filters_apply_to_every_number(full, admin):
    only_b = selectors.kpis(admin, f(op_zone=str(full.b.pk)))
    assert only_b["registered"] == 3 and only_b["eligible"] == 1 and only_b["observed"] == 1
    two_seat = selectors.kpis(admin, f(capacity="2"))
    assert two_seat["registered"] == 1 and two_seat["eligible"] == 1 and two_seat["observed"] == 1
    both = selectors.kpis(admin, f(op_zone=f"{full.a.pk},{full.b.pk}"))
    assert both["registered"] == 6


def test_periods_including_the_financial_year_boundary():
    assert filters.parse({"period": "fy"}, today=date(2027, 6, 30)).start == date(2026, 7, 1)
    assert filters.parse({"period": "fy"}, today=date(2027, 7, 1)).start == date(2027, 7, 1)
    assert filters.parse({"period": "fy"}, today=date(2027, 1, 15)).start == date(2026, 7, 1)
    t = date(2027, 3, 10)
    assert filters.parse({"period": "7d"}, today=t).start == date(2027, 3, 4)
    assert filters.parse({"period": "30d"}, today=t).start == date(2027, 2, 9)
    assert filters.parse({"period": "month"}, today=t).start == date(2027, 3, 1)
    custom = filters.parse({"period": "custom", "from": "2027-01-01", "to": "2027-01-31"}, today=t)
    assert (custom.start, custom.end) == (date(2027, 1, 1), date(2027, 1, 31))
    for bad in (
        {"period": "decade"},
        {"period": "custom", "from": "2027-02-01", "to": "2027-01-01"},
        {"capacity": "3"},
    ):
        with pytest.raises(ValueError):
            filters.parse(bad, today=t)


def test_the_period_decides_which_scans_and_revenue_count(full, admin):
    yesterday = timezone.now() - timedelta(days=1)
    scans.record_scan(
        actor=full.actor, registration=full.r5, lon=IN_ZONE[0], lat=IN_ZONE[1], scanned_at=yesterday
    )  # B vehicle in A, yesterday
    assert answers(admin)["Q9"]["value"] == 1
    assert answers(admin, period="7d")["Q9"]["value"] == 2


def test_a_zone_officer_sees_only_their_zone_and_the_admin_the_sum(full, admin, person):
    officer = person("cro")  # zone A only; no revenue page (the officer has it since X2.3)
    mine = selectors.kpis(officer, f())
    assert (mine["registered"], mine["eligible"], mine["suspended"], mine["fitness_expired"]) == (
        3,
        1,
        1,
        1,
    )
    assert mine["applications"] == {
        "submitted": 3,
        "approved": 1,
        "rejected": 0,
        "in_review": 2,
        "sla_breached": 1,
    }  # fmt: skip  (W5.1: "in review" = every status between submit and the decision)
    assert mine["revenue"] is None  # the zone officer has no revenue access (P5.2)
    everything = selectors.kpis(admin, f())
    other = selectors.kpis(person("officer", zone=full.b), f())
    for key in ("registered", "eligible", "suspended", "overdue"):
        assert everything[key] == mine[key] + other[key], key
    assert everything["applications"]["submitted"] == 5
    assert everything["revenue"]["total"] == "5750.00"


# ------------------------------------------------------------------ parity (SQL view vs Python)


def test_the_view_agrees_with_the_python_eligibility_for_every_failing_condition(full, person):
    actor = full.actor
    today = date.today()
    ok = make_registration(full.o1, full.a)
    make_certificate(ok, actor)
    cases = {
        "not_yet_valid": make_registration(full.o1, full.a, valid_from=today + timedelta(days=2)),
        "expired": make_registration(full.o1, full.a, valid_until=today - timedelta(days=1)),
        "life_over": make_registration(
            full.o1, full.a, economic_life_end=today - timedelta(days=1)
        ),
        "suspended": make_registration(full.o1, full.a, status="SUSPENDED"),
        "no_cert": make_registration(full.o1, full.a),
        "cert_expired": make_registration(full.o1, full.a),
        "cert_future": make_registration(full.o1, full.a),
        "cert_revoked": make_registration(full.o1, full.a),
        "cert_pending": make_registration(full.o1, full.a),
        "overdue": make_registration(full.o1, full.a),
        "waived": make_registration(full.o1, full.a),
        "last_day": make_registration(full.o1, full.a, valid_until=today),
    }
    for name, reg in cases.items():
        if name in (
            "not_yet_valid",
            "expired",
            "life_over",
            "suspended",
            "last_day",
            "overdue",
            "waived",
        ):
            make_certificate(reg, actor)
    make_certificate(
        cases["cert_expired"],
        actor,
        issued_on=today - timedelta(days=400),
        valid_until=today - timedelta(days=1),
    )
    make_certificate(
        cases["cert_future"],
        actor,
        issued_on=today + timedelta(days=1),
        valid_until=today + timedelta(days=366),
    )
    make_certificate(cases["cert_revoked"], actor, status="REVOKED")
    make_certificate(cases["cert_pending"], actor, status="PENDING_COUNTERSIGN")
    from apps.compliance.models import AnnualCycle

    for name, status in (("overdue", "OVERDUE"), ("waived", "WAIVED")):
        AnnualCycle.objects.create(
            registration=cases[name], cycle_no=2, period_start=today, period_end=today + timedelta(days=364),
            renewal_due_on=today, status=status,
        )  # fmt: skip
    checked = 0
    for row in VehicleStatus.objects.select_related("registration"):
        verdict = eligibility.eligibility(row.registration)
        assert row.legally_eligible == verdict.eligible, (row.registration_no, verdict.reasons)
        assert row.fitness_ok == (eligibility.NO_FITNESS not in verdict.reasons)
        assert row.dues_ok == (eligibility.CYCLE_OVERDUE not in verdict.reasons)
        checked += 1
    assert checked >= 18
    row = VehicleStatus.objects.get(pk=ok.pk)
    assert row.legally_eligible is True and row.fitness_valid_until is not None
    assert VehicleStatus.objects.get(pk=cases["waived"].pk).legally_eligible is True
    assert VehicleStatus.objects.get(pk=cases["last_day"].pk).legally_eligible is True
    assert not VehicleStatus.objects.filter(registration=full.r7).exists()  # cancelled


def test_the_view_columns_owner_ward_arrears_and_last_seen(full):
    scans.record_scan(actor=full.actor, registration=full.r1, lon=IN_ZONE[0], lat=IN_ZONE[1])
    row = VehicleStatus.objects.get(pk=full.r1.pk)
    assert row.owner_person_id == full.o1.pk and row.owner_vehicle_count == 3
    assert row.last_seen_result == "OK" and row.last_seen_at is not None
    r4 = VehicleStatus.objects.get(pk=full.r4.pk)
    assert str(r4.arrears) == "5750.00" and r4.overdue_cycles == 1 and r4.dues_ok is False
    assert VehicleStatus.objects.get(pk=full.r6.pk).capacity == 2


def test_the_ward_is_the_primary_garage_ward_else_the_owners_present_ward(full):
    from apps.fleet.models import VehicleGarage, open_period
    from apps.fleet.tests.factories import make_garage, make_ward

    ward = make_ward(70, full.a)
    garage = make_garage(ward)
    VehicleGarage.objects.create(
        vehicle=full.r1.vehicle, garage=garage, period=open_period(), is_primary=True
    )
    assert VehicleStatus.objects.get(pk=full.r1.pk).ward_id == ward.pk
    other_ward = make_ward(71, full.b)
    full.o2.present_ward = other_ward
    full.o2.save()
    assert VehicleStatus.objects.get(pk=full.r4.pk).ward_id == other_ward.pk  # owner's ward
    assert VehicleStatus.objects.get(pk=full.r2.pk).ward_id is None


# ------------------------------------------------------------------ the KPI materialised view


def test_the_materialised_view_agrees_with_the_live_numbers_after_a_refresh(full, admin):
    services.refresh_kpi_daily()
    today = date.today()
    rows = list(KpiDaily.objects.filter(day=today))
    assert sum(r.apps_submitted for r in rows) == 5
    assert sum(r.apps_approved for r in rows) == 1 and sum(r.apps_rejected for r in rows) == 1
    assert sum(r.scans for r in rows) == 3 and sum(r.out_of_zone_scans for r in rows) == 1
    assert sum(r.sla_breaches for r in rows) == 0  # the breaches are dated by their due day
    assert KpiDaily.objects.filter(day=today - timedelta(days=3)).first() is not None
    from decimal import Decimal

    assert sum((r.revenue_total for r in rows), Decimal("0")) == Decimal("5750.00")
    channels: dict[str, float] = {}
    for r in rows:
        for k, v in r.revenue_by_channel.items():
            channels[k] = channels.get(k, 0) + float(v)
    assert channels == {"MOCK": 1150.0, "COUNTER": 4600.0}
    fees: dict[str, float] = {}
    for r in rows:
        for k, v in r.revenue_by_fee.items():
            fees[k] = fees.get(k, 0) + float(v)
    assert fees == {"FITNESS": 1150.0, "RENEW_2P": 4600.0}


def test_trends_merge_history_from_the_view_with_today_live(full, admin):
    services.refresh_kpi_daily()
    cache.invalidate()
    out = selectors.trends(admin, "scans", f(period="7d"), "day")
    assert out["points"][-1] == {"bucket": date.today().isoformat(), "value": 3}
    # the view only knows what it had at refresh time; today is always live
    scans.record_scan(actor=full.actor, registration=full.r3, lon=IN_ZONE[0], lat=IN_ZONE[1])
    assert selectors.trends(admin, "scans", f(period="7d"), "day")["points"][-1]["value"] == 4
    month = selectors.trends(admin, "applications", f(period="month"), "month")
    assert month["points"][-1]["value"] == 5 and month["group"] == "month"
    rev = selectors.trends(admin, "revenue", f(period="7d"), "day")
    assert "interim" not in rev and rev["points"][-1]["value"] == "5750.00"
    regs = selectors.trends(admin, "registrations", f(period="today"), "day")
    assert regs["points"][-1]["value"] >= 6
    with pytest.raises(ValueError):
        selectors.trends(admin, "nonsense", f())


def test_the_map_summary_has_a_row_per_zone_with_colour_and_counts(full, admin, person):
    out = selectors.map_summary(admin, f())
    by = {z["code"]: z for z in out["zones"]}
    assert by[full.a.code]["registered"] == 3 and by[full.a.code]["eligible"] == 1
    assert by[full.a.code]["observed"] == 2 and by[full.b.code]["observed"] == 1
    assert by[full.a.code]["colour_hex"] == full.a.colour_hex and "quota" in by[full.a.code]
    mine = selectors.map_summary(person("officer"), f())
    assert [z["code"] for z in mine["zones"]] == [full.a.code]


# ------------------------------------------------------------------ drill-downs and the API


def test_every_drilldown_has_the_same_count_as_its_kpi(full, admin):
    client = api(admin)
    k = client.get(R + "kpis/").json()
    expected = {
        "registered": k["registered"], "eligible": k["eligible"], "not_eligible": k["not_eligible"],
        "overdue": k["overdue"], "fitness_expired": k["fitness_expired"], "suspended": k["suspended"],
        "owners_over_limit": k["owners_over_limit"], "observed": k["observed"],
        "out_of_zone": k["out_of_zone"], "in_review": k["applications"]["in_review"],
        "sla_breached": k["applications"]["sla_breached"],
    }  # fmt: skip
    for kpi, count in expected.items():
        r = client.get(f"{R}drilldown/{kpi}/")
        assert r.status_code == 200, (kpi, r.content)
        assert r.json()["count"] == count, kpi
    rev = client.get(f"{R}drilldown/revenue/").json()
    assert rev["count"] == 2 and {x["invoice_no"][:4] for x in rev["results"]} == {"INV-"}
    reasons = {
        r: client.get(f"{R}drilldown/not_eligible/", {"reason": r}).json()["count"]
        for r in ("registration", "fitness", "dues", "status")
    }
    assert reasons == {"registration": 1, "fitness": 1, "dues": 1, "status": 1}


def test_drilldown_rows_carry_the_columns_a_list_needs_and_page(full, admin):
    r = api(admin).get(R + "drilldown/registered/", {"page_size": 2}).json()
    assert r["count"] == 6 and len(r["results"]) == 2 and r["next"]
    row = r["results"][0]
    assert {
        "registration_no",
        "plate_no_bn",
        "zone",
        "capacity",
        "legally_eligible",
        "arrears",
        "last_seen_at",
    } <= set(row)
    sla = api(admin).get(R + "drilldown/sla_breached/").json()["results"]
    assert {a["application_no"] for a in sla} == {"APP-R-1", "APP-R-3"}
    assert api(admin).get(R + "drilldown/nonsense/").status_code == 404


def test_drilldowns_need_the_page_permission_of_the_list_they_open(full, person):
    officer = person("cro")  # page.vehicles yes; page.revenue no (the officer has it since X2.3)
    assert api(officer).get(R + "drilldown/registered/").status_code == 200
    assert api(officer).get(R + "drilldown/revenue/").status_code == 403
    assert api(officer).get(R + "kpis/").status_code == 200
    assert api(person("officer")).get(R + "drilldown/registered/").json()["count"] == 3


def test_endpoints_need_the_dashboard_permission_and_validate_their_parameters(
    full, admin, django_user_model
):
    nobody = django_user_model.objects.create_user(
        "n@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    for path in ("kpis/", "questions/", "map-summary/", "trends/?metric=scans"):
        assert api(nobody).get(R + path).status_code == 403, path
        assert api().get(R + path).status_code in (401, 403)
        assert api(admin).get(R + path).status_code == 200, path
    assert api(admin).get(R + "kpis/?period=decade").status_code == 400
    assert api(admin).get(R + "trends/?metric=bogus").status_code == 400
    q = api(admin).get(R + "questions/?period=month&op_zone=" + str(full.a.pk)).json()
    assert (
        set(q["answers"]) == {f"Q{i}" for i in range(1, 14)} and q["filters"]["period"] == "month"
    )
    assert q["answers"]["Q1"]["value"] == 3


# ------------------------------------------------------------------ cache


def test_answers_are_cached_per_scope_and_dropped_by_events(full, admin, person):
    client = api(admin)
    first = client.get(R + "kpis/").json()["registered"]
    make_registration(full.o1, full.a)  # not announced: the cached answer stays for up to 60 s
    assert client.get(R + "kpis/").json()["registered"] == first
    log = events.emit("registration.issued", payload={"registration_id": full.r1.pk})
    events.dispatch(log.pk)  # the subscriber bumps the cache version
    assert client.get(R + "kpis/").json()["registered"] == first + 1
    a, b = person("officer"), person("officer")  # equal scopes share an entry, others do not
    assert cache.scope_key(a) == cache.scope_key(b) != cache.scope_key(admin)


def test_a_paid_invoice_and_a_scan_also_drop_the_cache(full, admin):
    client = api(admin)
    assert client.get(R + "kpis/").json()["revenue"]["total"] == "5750.00"
    events.dispatch(events.emit("invoice.paid", payload={"invoice_id": "x"}).pk)
    assert cache.version() > 0
    before = cache.version()
    events.dispatch(events.emit("scan.recorded", payload={"scan_id": 1}).pk)
    assert cache.version() != before
