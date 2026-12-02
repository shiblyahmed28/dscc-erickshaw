from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core.models import AuditLog
from apps.finance import fees
from apps.finance.models import FeeType

pytestmark = pytest.mark.django_db
F = "/api/v1/finance/"


def api(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture(autouse=True)
def seeded():
    call_command("seed_fees", verbosity=0)


def days(n):
    return (timezone.localdate() + timedelta(days=n)).isoformat()


def change(**kw):
    return {
        "amount": "9000",
        "effective_from": days(30),
        "gazette_ref": "Notice 9/2026",
        "reason": "Revised schedule",
        **kw,
    }


def test_viewing_needs_page_settings_and_writing_needs_fees_manage(grant, django_user_model):
    user = django_user_model.objects.create_user("f@dscc.local", "pw-12345-test", user_type="STAFF")
    fee = FeeType.objects.get(code="REG_2P")
    assert api(user).get(F + "fee-types/").status_code == 403
    grant(
        user, "page.settings", "settings.rules_manage"
    )  # the rules permission does not cover fees
    assert api(user).get(F + "fee-types/").status_code == 200
    assert api(user).get(F + "fee-types/REG_2P/versions/").status_code == 200
    for method, path, payload in (
        ("post", F + "fee-types/REG_2P/versions/", change()),
        ("patch", f"{F}fee-types/versions/{fee.pk}/", {"reason": "x"}),
        ("delete", f"{F}fee-types/versions/{fee.pk}/", {"reason": "x"}),
    ):
        assert getattr(api(user), method)(path, payload, format="json").status_code == 403
    grant(user, "settings.fees_manage")
    assert (
        api(user).post(F + "fee-types/REG_2P/versions/", change(), format="json").status_code == 201
    )


def test_the_fee_table_has_every_code_with_current_next_and_pending(admin_user):
    api(admin_user).post(F + "fee-types/REG_2P/versions/", change(), format="json")
    rows = {r["code"]: r for r in api(admin_user).get(F + "fee-types/").json()}
    # W10.1 added FINE; audit X1: the retired fee is not listed; X3.2: the 12 licence fees
    assert len(rows) == 28
    assert "OWNER_INFO_CHANGE" not in rows
    reg = rows["REG_2P"]
    assert (
        reg["current"]["amount"] == "8000.00"
        and reg["next"]["amount"] == "9000.00"
        and reg["version_count"] == 2
    )
    assert (
        reg["passenger_capacity"] == 2
        and reg["pending"] is False
        and reg["current"]["editable"] is False
        and reg["next"]["editable"] is True
    )
    for code in ("DUP_PLATE", "DUP_BLUE_BOOK", "LATE_RENEWAL"):
        assert (
            rows[code]["pending"] is True
            and rows[code]["current"]["is_active"] is False
            and rows[code]["current"]["note_en"]
        )
    assert (
        rows["FORM"]["current"]["amount"] == "100.00"
        and rows["FITNESS"]["passenger_capacity"] is None
    )


def test_changing_reg_2p_from_next_month_keeps_todays_price(admin_user):
    resp = api(admin_user).post(F + "fee-types/REG_2P/versions/", change(), format="json")
    assert resp.status_code == 201
    assert resp.json()["fee"]["amount"] == "9000.00" and resp.json()["plan"]["adjusts"][0][
        "new_effective_to"
    ] == days(30)
    assert fees.get_fee("REG_2P").amount == Decimal("8000.00")
    assert fees.get_fee("REG_2P", on=timezone.localdate() + timedelta(days=30)).amount == Decimal(
        "9000.00"
    )
    history = api(admin_user).get(F + "fee-types/REG_2P/versions/").json()
    assert [(h["amount"], h["status"]) for h in history] == [
        ("8000.00", "CURRENT"),
        ("9000.00", "FUTURE"),
    ]
    audit = AuditLog.objects.get(entity="finance.fee_type")
    assert (
        audit.after["gazette_ref"] == "Notice 9/2026"
        and audit.after["reason"] == "Revised schedule"
    )
    assert audit.before["amount"] == "8000.00" and audit.after["amount"] == "9000.00"


def test_money_is_exact_and_floats_are_refused(admin_user):
    c = api(admin_user)
    ok = c.post(F + "fee-types/FITNESS/versions/", change(amount="1250.50"), format="json")
    assert ok.json()["fee"]["amount"] == "1250.50"
    for bad in (12.5, "1.234", -1, "x"):
        resp = c.post(
            F + "fee-types/FITNESS/versions/",
            change(amount=bad, effective_from=days(60)),
            format="json",
        )
        assert resp.status_code == 422 and resp.json()["code"] == "FEE_AMOUNT_INVALID", bad


def test_dry_run_and_errors(admin_user):
    c = api(admin_user)
    dry = c.post(F + "fee-types/REG_2P/versions/?dry_run=true", change(), format="json")
    assert (
        dry.status_code == 200
        and dry.json()["fee"] is None
        and FeeType.objects.filter(code="REG_2P").count() == 1
    )
    assert c.post(F + "fee-types/NOPE/versions/", change(), format="json").status_code == 422
    assert c.get(F + "fee-types/NOPE/versions/").status_code == 404
    assert (
        c.post(
            F + "fee-types/REG_2P/versions/", change(effective_from=days(-1)), format="json"
        ).json()["code"]
        == "VERSION_PAST_LOCKED"
    )
    assert (
        c.post(F + "fee-types/REG_2P/versions/", {"amount": "1"}, format="json").status_code == 400
    )


def test_a_pending_fee_is_switched_on_with_a_dated_change(admin_user):
    c = api(admin_user)
    resp = c.post(
        F + "fee-types/DUP_PLATE/versions/",
        change(amount="500", effective_from=days(1), is_active=True),
        format="json",
    )
    assert (
        resp.status_code == 201
        and resp.json()["fee"]["is_active"] is True
        and resp.json()["fee"]["note_en"] == ""
    )
    assert fees.get_fee("DUP_PLATE", on=timezone.localdate() + timedelta(days=1)).amount == Decimal(
        "500.00"
    )


def test_edit_and_delete_future_fee_versions(admin_user):
    c = api(admin_user)
    made = c.post(F + "fee-types/REG_2P/versions/", change(), format="json").json()["fee"]
    edited = c.patch(
        f"{F}fee-types/versions/{made['id']}/",
        {"amount": "9500", "reason": "adjusted"},
        format="json",
    )
    assert edited.status_code == 200 and edited.json()["fee"]["amount"] == "9500.00"
    current = FeeType.objects.get(code="REG_2P", effective_to__isnull=False)
    assert (
        c.patch(
            f"{F}fee-types/versions/{current.pk}/", {"amount": "1", "reason": "x"}, format="json"
        ).json()["code"]
        == "VERSION_IN_EFFECT"
    )
    assert (
        c.delete(
            f"{F}fee-types/versions/{made['id']}/", {"reason": "withdrawn"}, format="json"
        ).status_code
        == 200
    )
    assert FeeType.objects.filter(code="REG_2P").count() == 1
    assert (
        c.delete(
            f"{F}fee-types/versions/00000000-0000-0000-0000-000000000000/",
            {"reason": "x"},
            format="json",
        ).status_code
        == 404
    )


def test_the_quote_helper(grant, django_user_model):
    user = django_user_model.objects.create_user("q@dscc.local", "pw-12345-test", user_type="STAFF")
    assert api(user).get(F + "fees/quote/?code=REG_4P").status_code == 403
    grant(user, "page.revenue")  # either permission may ask for a quote
    ok = api(user).get(F + "fees/quote/?code=REG_4P&capacity=4").json()
    assert (
        ok["amount"] == "10000.00"
        and ok["code"] == "REG_4P"
        and ok["gazette_ref"].startswith("S.R.O.")
    )
    at = api(user).get(F + "fees/quote/?code=FORM&on=2026-11-02")
    assert at.status_code == 422 and at.json()["code"] == "FEE_NOT_CONFIGURED"
    assert api(user).get(F + "fees/quote/?code=DUP_PLATE").json()["code"] == "FEE_NOT_CONFIGURED"
    assert (
        api(user).get(F + "fees/quote/?code=REG_4P&capacity=2").json()["code"]
        == "FEE_CAPACITY_INVALID"
    )
    assert api(user).get(F + "fees/quote/?code=REG_4P&capacity=x").status_code == 400
