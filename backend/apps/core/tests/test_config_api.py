import hashlib
from datetime import date, timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import calendar, storage
from apps.core.models import AuditLog, File, RegulatoryRule, WorkingDay

pytestmark = pytest.mark.django_db
R, C = "/api/v1/core/rules/", "/api/v1/core/calendar/"


def api(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture(autouse=True)
def seeded():
    call_command("seed_rules", verbosity=0)


def days(n):
    return timezone.localdate() + timedelta(days=n)


def body(**kw):
    return {
        "value": 42,
        "effective_from": days(30).isoformat(),
        "gazette_ref": "Notice 4/2026",
        "reason": "Annual review",
        **kw,
    }


# ---------------------------------------------------------------- permissions


@pytest.mark.parametrize(
    ("method", "path", "viewer_ok"),
    [
        ("get", R, True),
        ("get", R + "schemas/", True),
        ("get", R + "HORN_MAX_DB/history/", True),
        ("get", C, True),
        ("get", C + f"working-days/?from={timezone.localdate()}&n=3", True),
    ],
)
def test_viewing_needs_page_settings(grant, django_user_model, method, path, viewer_ok):
    user = django_user_model.objects.create_user("v@dscc.local", "pw-12345-test", user_type="STAFF")
    assert getattr(api(user), method)(path).status_code == 403
    grant(user, "page.settings")
    assert getattr(api(user), method)(path).status_code == 200


def test_every_write_needs_rules_manage(grant, django_user_model):
    user = django_user_model.objects.create_user("w@dscc.local", "pw-12345-test", user_type="STAFF")
    grant(user, "page.settings", "settings.fees_manage")  # fees permission is not enough
    rule = RegulatoryRule.objects.get(code="HORN_MAX_DB")
    day = days(40).isoformat()
    calls = [
        ("post", R + "HORN_MAX_DB/versions/", body()),
        ("patch", f"{R}versions/{rule.pk}/", {"reason": "x"}),
        ("delete", f"{R}versions/{rule.pk}/", {"reason": "x"}),
        ("put", f"{C}{day}/", {"is_working_day": False, "reason": "x"}),
        ("delete", f"{C}{day}/", {"reason": "x"}),
        ("post", C + "import/", {"file_id": "00000000-0000-0000-0000-000000000000"}),
    ]
    for method, path, payload in calls:
        assert getattr(api(user), method)(path, payload, format="json").status_code == 403, (
            method,
            path,
        )
    grant(user, "settings.rules_manage")
    assert api(user).post(R + "HORN_MAX_DB/versions/", body(), format="json").status_code == 201


def test_anonymous_and_citizens_are_refused(api_client, django_user_model, grant):
    assert api_client.get(R).status_code == 401
    citizen = django_user_model.objects.create_user("c@example.com")
    grant(citizen, "page.settings")
    citizen.user_type = (
        "CITIZEN"  # W1.1: citizens cannot hold roles: turn a staff user into one in memory
    )
    assert api(citizen).get(R).status_code == 403


# ---------------------------------------------------------------- rules


def test_the_rule_list_has_current_next_schema_and_counts(admin_user):
    api(admin_user).post(R + "HORN_MAX_DB/versions/", body(), format="json")
    rows = {r["code"]: r for r in api(admin_user).get(R).json()}
    # 21 rule codes: X9.1 H.4 (2) retired FITNESS_VALIDITY_MONTHS from the rule table — the
    # fitness validity is a Police setting, not a rule (ADR-X71).
    assert len(rows) == 21
    assert "FITNESS_VALIDITY_MONTHS" not in rows
    horn = rows["HORN_MAX_DB"]
    assert (
        horn["current"]["value"] == 40
        and horn["current"]["status"] == "CURRENT"
        and horn["current"]["editable"] is False
    )
    assert (
        horn["next"]["value"] == 42
        and horn["next"]["status"] == "FUTURE"
        and horn["next"]["editable"] is True
    )
    assert horn["schema"]["type"] == "integer" and horn["version_count"] == 2
    assert rows["MAX_REG_PER_NID"]["schema"]["properties"]["mode"]["enum"] == ["WARN", "BLOCK"]
    assert (
        rows["REG_VALIDITY_YEARS"]["version_count"] == 2
        and rows["REG_VALIDITY_YEARS"]["current"]["value"] == 12
    )


def test_schemas_and_history(admin_user):
    schemas = api(admin_user).get(R + "schemas/").json()
    assert set(schemas) == set(r["code"] for r in api(admin_user).get(R).json())
    hist = api(admin_user).get(R + "REG_VALIDITY_YEARS/history/").json()
    assert [(h["value"], h["status"]) for h in hist] == [(5, "PAST"), (12, "CURRENT")]
    assert api(admin_user).get(R + "NOPE/history/").status_code == 404


def test_changing_a_rule_returns_the_plan_and_audits_reference_and_reason(admin_user):
    resp = api(admin_user).post(R + "HORN_MAX_DB/versions/", body(), format="json")
    assert resp.status_code == 201
    out = resp.json()
    assert (
        out["rule"]["value"] == 42
        and out["plan"]["kind"] == "change"
        and out["plan"]["back_dated"] is False
    )
    assert (
        out["plan"]["adjusts"][0]["new_effective_to"] == days(30).isoformat()
        and out["plan"]["open_deadlines"] == []
    )
    audit = AuditLog.objects.get(entity="core.rule")
    assert (
        audit.after["gazette_ref"] == "Notice 4/2026" and audit.after["reason"] == "Annual review"
    )


def test_dry_run_reports_the_plan_without_writing(admin_user):
    resp = api(admin_user).post(R + "HORN_MAX_DB/versions/?dry_run=true", body(), format="json")
    assert (
        resp.status_code == 200
        and resp.json()["rule"] is None
        and resp.json()["plan"]["effective_from"] == days(30).isoformat()
    )
    assert (
        RegulatoryRule.objects.filter(code="HORN_MAX_DB").count() == 1
        and AuditLog.objects.count() == 0
    )


def test_validation_and_business_errors(admin_user):
    c = api(admin_user)
    assert c.post(R + "HORN_MAX_DB/versions/", {"value": 42}, format="json").status_code == 400
    assert c.post(R + "NOPE/versions/", body(), format="json").status_code == 404
    bad = c.post(R + "HORN_MAX_DB/versions/", body(value=-5), format="json")
    assert (
        bad.status_code == 422 and bad.json()["code"] == "RULE_INVALID" and bad.json()["message_bn"]
    )
    no_ref = c.post(R + "HORN_MAX_DB/versions/", body(gazette_ref=""), format="json")
    assert no_ref.status_code == 422 and no_ref.json()["code"] == "REFERENCE_REQUIRED"
    past = c.post(
        R + "HORN_MAX_DB/versions/", body(effective_from=days(-2).isoformat()), format="json"
    )
    assert past.status_code == 422 and past.json()["code"] == "VERSION_PAST_LOCKED"


def test_back_dating_is_open_to_a_super_admin_only(super_admin_user):
    resp = api(super_admin_user).post(
        R + "HORN_MAX_DB/versions/", body(effective_from=days(-2).isoformat()), format="json"
    )
    assert resp.status_code == 201 and resp.json()["plan"]["back_dated"] is True
    me = api(super_admin_user).get("/api/v1/iam/me/").json()
    assert me["is_super_admin"] is True


def test_nid_mode_switch_through_the_api_is_effective_immediately(admin_user):
    resp = api(admin_user).post(
        R + "MAX_REG_PER_NID/versions/",
        body(value={"limit": 5, "mode": "BLOCK"}, effective_from=days(0).isoformat()),
        format="json",
    )
    assert resp.status_code == 201
    from apps.core import rules

    assert rules.nid_limit().mode == "BLOCK"
    again = api(admin_user).post(
        R + "MAX_REG_PER_NID/versions/",
        body(value={"limit": 5, "mode": "WARN"}, effective_from=days(0).isoformat()),
        format="json",
    )
    assert again.status_code == 422 and again.json()["code"] == "VERSION_START_EXISTS"


def test_future_versions_are_editable_and_deletable_through_the_api(admin_user):
    c = api(admin_user)
    made = c.post(R + "HORN_MAX_DB/versions/", body(), format="json").json()["rule"]
    current = RegulatoryRule.objects.get(code="HORN_MAX_DB", effective_to__isnull=False)
    assert (
        c.patch(f"{R}versions/{current.pk}/", {"value": 1, "reason": "x"}, format="json").json()[
            "code"
        ]
        == "VERSION_IN_EFFECT"
    )
    dry = c.patch(
        f"{R}versions/{made['id']}/?dry_run=true", {"value": 44, "reason": "x"}, format="json"
    )
    assert dry.status_code == 200 and RegulatoryRule.objects.get(pk=made["id"]).value == 42
    edited = c.patch(
        f"{R}versions/{made['id']}/",
        {"value": 44, "gazette_ref": "Amended", "reason": "typo"},
        format="json",
    )
    assert (
        edited.status_code == 200
        and edited.json()["rule"]["value"] == 44
        and edited.json()["rule"]["gazette_ref"] == "Amended"
    )
    gone = c.delete(f"{R}versions/{made['id']}/", {"reason": "withdrawn"}, format="json")
    assert gone.status_code == 200 and gone.json()["plan"]["kind"] == "delete"
    assert RegulatoryRule.objects.filter(code="HORN_MAX_DB").count() == 1
    assert (
        c.delete(f"{R}versions/{current.pk}/", {"reason": "x"}, format="json").json()["code"]
        == "VERSION_IN_EFFECT"
    )
    assert (
        c.delete(
            f"{R}versions/00000000-0000-0000-0000-000000000000/", {"reason": "x"}, format="json"
        ).status_code
        == 404
    )


# ---------------------------------------------------------------- calendar


def test_calendar_year_lists_exceptions_and_weekends(admin_user):
    call_command("seed_calendar", year=2026, verbosity=0)
    data = api(admin_user).get(C + "?year=2026").json()
    assert data["year"] == 2026 and data["weekend_days"] == [4, 5]
    assert (
        len(data["exceptions"]) == 6
        and data["exceptions"][0]["date"] == "2026-02-21"
        and data["exceptions"][0]["past"] is True
    )
    assert api(admin_user).get(C + "?year=abc").status_code == 400
    assert api(admin_user).get(C + "?year=1900").status_code == 400
    assert api(admin_user).get(C).json()["year"] == timezone.localdate().year


def test_setting_and_clearing_a_date_over_the_api(admin_user):
    day = days(15)
    while day.weekday() != 0:
        day += timedelta(days=1)
    c = api(admin_user)
    put = c.put(
        f"{C}{day}/",
        {"is_working_day": False, "note_en": "Test", "note_bn": "পরীক্ষা", "reason": "Notice"},
        format="json",
    )
    assert (
        put.status_code == 200
        and put.json()["is_working_day"] is False
        and put.json()["exception"]["note_en"] == "Test"
    )
    assert calendar.is_working_day(day) is False
    cleared = c.delete(f"{C}{day}/", {"reason": "cancelled"}, format="json")
    assert (
        cleared.status_code == 200
        and cleared.json()["is_working_day"] is True
        and cleared.json()["exception"] is None
    )
    assert (
        c.put(f"{C}{day}/", {"is_working_day": False, "reason": ""}, format="json").json()["code"]
        == "REASON_REQUIRED"
    )
    past = days(-2)
    resp = c.put(
        f"{C}{past}/",
        {"is_working_day": past.weekday() in calendar.WEEKEND_DAYS, "reason": "x"},
        format="json",
    )
    assert resp.status_code == 422 and resp.json()["code"] == "CALENDAR_PAST_LOCKED"
    assert (
        c.put(
            C + "2026-13-45/", {"is_working_day": False, "reason": "x"}, format="json"
        ).status_code
        == 404
    )


def test_working_days_helper(admin_user):
    c = api(admin_user)
    resp = c.get(C + "working-days/?from=2026-11-05&n=30")
    expected = calendar.add_working_days(date(2026, 11, 5), 30).isoformat()
    assert resp.status_code == 200
    assert resp.json() == {"from": "2026-11-05", "n": 30, "result": expected}
    assert c.get(C + "working-days/?from=2026-11-05&n=0").json()["result"] == "2026-11-05"
    for q in (
        "?n=3",
        "?from=bad&n=3",
        "?from=2026-11-05&n=x",
        "?from=2026-11-05&n=-1",
        "?from=2026-11-05&n=99999",
    ):
        assert c.get(C + "working-days/" + q).status_code == 400, q


def test_csv_import_preview_then_commit_over_the_api(admin_user, monkeypatch):
    friday = days(20)
    while friday.weekday() != 4:
        friday += timedelta(days=1)
    monday = friday + timedelta(days=3)
    lines = [f"{monday},false,ছুটি,Holiday", f"{friday},true,,Special", "bad,false,,"]
    data = ("date,is_working_day,note_bn,note_en\n" + "\n".join(lines) + "\n").encode()
    monkeypatch.setattr(storage, "read_object", lambda key, *, max_bytes: data)
    f = File.objects.create(
        bucket="b",
        object_key="x.csv",
        original_name="h.csv",
        mime_type="text/csv",
        size_bytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        purpose="IMPORT",
    )
    c = api(admin_user)
    prev = c.post(C + "import/", {"file_id": str(f.pk), "commit": False}, format="json")
    assert (
        prev.status_code == 200
        and prev.json()["errors"] == 1
        and prev.json()["rows"][2]["errors"] == ["date_invalid"]
    )
    blocked = c.post(
        C + "import/", {"file_id": str(f.pk), "commit": True, "reason": "yearly"}, format="json"
    )
    assert (
        blocked.status_code == 422
        and blocked.json()["code"] == "CSV_INVALID"
        and blocked.json()["data"]["errors"] == 1
    )
    assert WorkingDay.objects.count() == 0
    clean = f"date,is_working_day,note_bn,note_en\n{monday},false,ছুটি,Holiday\n".encode()
    monkeypatch.setattr(storage, "read_object", lambda key, *, max_bytes: clean)
    done = c.post(
        C + "import/", {"file_id": str(f.pk), "commit": True, "reason": "yearly"}, format="json"
    )
    assert (
        done.status_code == 200
        and done.json()["committed"] is True
        and WorkingDay.objects.filter(pk=monday).exists()
    )
