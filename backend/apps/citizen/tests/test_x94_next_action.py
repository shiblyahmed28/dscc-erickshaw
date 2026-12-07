# ruff: noqa: F811  (the fixtures are imported from test_clarification)
"""X9.4: one ``next_action`` for every application: the state map is complete, the list, the
tracker and the dashboard agree, the answer changes when the citizen acts, the officer sees the
same tracker with who is waited for, and a citizen never sees another's."""

import json
import logging
from types import SimpleNamespace

import pytest

from apps.citizen import next_actions
from apps.workflow import approvals, simulation
from apps.workflow.enums import ApplicationState
from apps.workflow.models import Application

from .conftest import api
from .test_application import C
from .test_clarification import (  # noqa: F401  (fixtures)
    admin_officer,
    chain,
    online,
    reviewer,
    submitted_online,
)

pytestmark = pytest.mark.django_db


def test_every_state_has_a_mapped_code_and_a_catalogue_entry():
    missing = [s for s in ApplicationState.values if s not in next_actions.STATE_MAP]
    assert missing == [], f"states without a next-action mapping: {missing}"
    for code, party in next_actions.STATE_MAP.values():
        assert code in next_actions.CATALOGUE
        assert party in {"CITIZEN", "DSCC", "POLICE", "COMMITTEE", "NONE"}


def test_an_unmapped_state_waits_for_dscc_and_logs_a_warning(caplog):
    app = SimpleNamespace(state="SOMETHING_NEW", submitted_at=None, type="NEW", pk="x")
    with caplog.at_level(logging.WARNING):
        step = next_actions.next_action(app)
    assert step["code"] == "WAIT_DSCC" and step["blocking_party"] == "DSCC"
    assert step["button"] is None
    assert "SOMETHING_NEW" in caplog.text


def test_a_fee_due_shows_the_pay_button_on_the_list_the_tracker_and_the_dashboard(
    make_citizen, world
):
    citizen, app_id = submitted_online(make_citizen, world)
    c = api(citizen)
    row = next(r for r in c.get(f"{C}applications/").json() if r["id"] == app_id)
    step = row["next_step"]
    assert step["code"] == "PAY_FEE" and step["blocking_party"] == "CITIZEN"
    assert step["button"]["target"].startswith("/dues/") and step["button"]["target"].endswith(
        "/pay"
    )
    assert step["due_at"] and step["amount"]
    tr = c.get(f"{C}applications/{app_id}/tracker/").json()
    assert tr["next_step"] == step
    assert tr["waiting_for"]["party"] == "CITIZEN"
    assert {s["progress"] for s in tr["steps"]} <= {
        "DONE",
        "CURRENT",
        "PENDING",
        "SKIPPED",
        "FAILED",
    }
    assert any(s["progress"] == "CURRENT" for s in tr["steps"])
    todo = c.get(f"{C}actions/").json()
    assert [t["id"] for t in todo] == [app_id]
    assert todo[0]["next_step"]["code"] == "PAY_FEE"


def test_paying_changes_the_next_step_at_once(make_citizen, world, django_user_model):
    citizen, app_id = submitted_online(make_citizen, world)
    admin = admin_officer(django_user_model)
    c = api(citizen)
    before = c.get(f"{C}applications/{app_id}/tracker/").json()["next_step"]["code"]
    assert before == "PAY_FEE"
    assert simulation.pay(Application.objects.get(pk=app_id), admin)
    after = c.get(f"{C}applications/{app_id}/tracker/").json()["next_step"]
    assert after["code"] != "PAY_FEE"
    assert (
        after["code"] == "BOOK_APPOINTMENT"
        and after["button"]["target"] == f"/applications/{app_id}"
    )


def test_waiting_for_the_office_is_not_on_the_citizens_to_do_list(online):
    o = online
    c = api(o["citizen"])
    tr = c.get(f"{C}applications/{o['id']}/tracker/").json()
    assert tr["next_step"]["code"] == "WAIT_DSCC" and tr["next_step"]["button"] is None
    assert tr["waiting_for"]["party"] == "DSCC"
    assert c.get(f"{C}actions/").json() == []
    text = json.dumps(tr, default=str)
    assert o["verification_officer"].email not in text  # never a name or an address


def test_a_returned_application_asks_the_citizen_to_answer(online):
    o = online
    approvals.return_for_correction(
        actor=o["verification_officer"], task=o["task"], reason="Your NID copy is unreadable"
    )
    c = api(o["citizen"])
    step = c.get(f"{C}applications/{o['id']}/tracker/").json()["next_step"]
    assert step["code"] == "ANSWER_RETURN" and step["blocking_party"] == "CITIZEN"
    assert [t["id"] for t in c.get(f"{C}actions/").json()] == [o["id"]]


def test_another_citizen_gets_a_neutral_404_and_an_empty_list(online, make_citizen):
    o = online
    stranger = api(make_citizen())
    assert stranger.get(f"{C}applications/{o['id']}/tracker/").status_code == 404
    assert stranger.get(f"{C}actions/").json() == []


def test_the_officer_sees_the_same_tracker_and_who_is_waited_for(online, django_user_model):
    o = online
    admin = django_user_model.objects.get(email="dscc.admin@dscc.local")  # made by `online`
    body = api(admin).get(f"/api/v1/workflow/applications/{o['id']}/tracker/").json()
    citizen_view = api(o["citizen"]).get(f"{C}applications/{o['id']}/tracker/").json()
    assert body["next_step"] == citizen_view["next_step"]
    assert body["waiting_for"]["party"] == "DSCC" and body["waiting_for"]["since"]
    assert all("progress" in s for s in body["steps"])


def test_the_email_of_a_state_change_ends_with_the_next_step(online):
    from apps.notify import catalogue, defaults, rendering

    o = online
    approvals.return_for_correction(
        actor=o["verification_officer"], task=o["task"], reason="Your NID copy is unreadable"
    )
    app = Application.objects.get(pk=o["id"])
    values = {**catalogue._application_context(app).values, "recipient_name": "Rahim"}
    mail = defaults.DEFAULTS["application.returned"][1]["EMAIL"]
    body_en = rendering.render(mail.body_en, values, "en")
    body_bn = rendering.render(mail.body_bn, values, "bn")
    assert body_en.endswith("Correct what was asked and submit again.")
    assert "Next step:" in body_en and "পরবর্তী ধাপ:" in body_bn
    assert "{{" not in body_en and "{{" not in body_bn
