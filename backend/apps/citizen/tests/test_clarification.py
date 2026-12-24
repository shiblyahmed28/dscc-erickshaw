import pytest
from django.core.management import call_command

from apps.iam import access
from apps.iam.enums import ScopeType
from apps.iam.models import Role, UserRole
from apps.workflow import approvals, simulation
from apps.workflow.models import Application, ApprovalTask

from .conftest import api, my_file
from .test_application import C, fill, start
from .test_security import citizen_with_profile

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def chain(db):
    call_command("seed_permissions", verbosity=0)
    call_command("seed_roles", verbosity=0)
    call_command("seed_policies", verbosity=0)


@pytest.fixture
def reviewer(django_user_model, world):
    user = django_user_model.objects.create_user(
        "rev@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    UserRole.objects.create(
        user=user,
        role=Role.objects.get(code="officer"),
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[world.zone.pk],
    )
    access.bump_user_version(user.pk)
    return user


def submitted_online(make_citizen, world):
    """A bought form whose Form-1 was submitted online: it waits for the fitness fee."""
    citizen = citizen_with_profile(make_citizen)
    app_id, _ = start(citizen)
    c = api(citizen)
    fill(c, app_id, world, citizen)
    done = c.post(f"{C}applications/{app_id}/submit/").json()
    assert done["state"] == "FITNESS_FEE_DUE"
    return citizen, app_id


def admin_officer(django_user_model):
    """A DSCC administrator: pays (mock) and acts on every task in the simulation helpers."""
    admin = django_user_model.objects.create_user(
        "dscc.admin@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    UserRole.objects.create(
        user=admin, role=Role.objects.get(code="dscc_admin"), scope_type=ScopeType.ALL
    )
    access.bump_user_version(admin.pk)
    return admin


@pytest.fixture
def online(make_citizen, world, reviewer, django_user_model):
    """An online application that went through fitness and the registration fee and now waits for
    the DSCC verification officer (W5.1 order)."""
    citizen, app_id = submitted_online(make_citizen, world)
    admin = admin_officer(django_user_model)
    app = simulation.run_to_end(
        Application.objects.get(pk=app_id), payer=admin, officer=admin, stop_at=("VERIFICATION",)
    )
    assert app.state == "UNDER_DSCC_VERIFICATION"
    task = ApprovalTask.objects.get(application_id=app_id, status="PENDING")
    return {"citizen": citizen, "id": app_id, "task": task, "officer": reviewer}


def test_a_question_reaches_the_citizen_who_answers_and_the_clock_restarts(online, make_citizen):
    o = online
    item = approvals.request_clarification(
        actor=o["officer"], task=o["task"], question="Which garage do you use?"
    )
    detail = api(o["citizen"]).get(f"{C}applications/{o['id']}/").json()
    assert detail["state"] == "UNDER_DSCC_VERIFICATION"  # a question does not change the status
    assert [q["question"] for q in detail["open_clarifications"]] == ["Which garage do you use?"]
    # the clock is stopped for the citizen, so the list, the to-do card and the officer say so
    row = api(o["citizen"]).get(f"{C}applications/").json()[0]["next_step"]
    assert (row["code"], row["blocking_party"]) == ("ANSWER_QUESTION", "CITIZEN")
    assert row["button"]["target"] == f"/applications/{o['id']}"
    assert [a["id"] for a in api(o["citizen"]).get(f"{C}actions/").json()] == [o["id"]]
    events = [
        e["event"] for e in api(o["citizen"]).get(f"{C}applications/{o['id']}/timeline/").json()
    ]
    assert "CLARIFICATION_REQUESTED" in events

    url = f"{C}applications/{o['id']}/clarifications/{item.pk}/answer/"
    assert (
        api(make_citizen()).post(url, {"answer": "x"}, format="json").status_code == 404
    )  # not theirs
    assert api(o["citizen"]).post(url, {"answer": ""}, format="json").status_code == 400
    stranger_file = my_file(make_citizen())
    bad = api(o["citizen"]).post(
        url, {"answer": "Z9", "file_ids": [str(stranger_file.pk)]}, format="json"
    )
    assert bad.status_code == 422 and bad.json()["code"] == "DOCUMENT_FILE_INVALID"
    mine = my_file(o["citizen"])
    ok = api(o["citizen"]).post(
        url, {"answer": "The Z9 garage", "file_ids": [str(mine.pk)]}, format="json"
    )
    assert ok.status_code == 200 and ok.json()["open_clarifications"] == []
    row = api(o["citizen"]).get(f"{C}applications/").json()[0]["next_step"]
    assert row["code"] == "WAIT_DSCC"
    assert api(o["citizen"]).get(f"{C}actions/").json() == []
    o["task"].refresh_from_db()
    assert o["task"].paused_at is None
    # the officer who asked reads the answer and its files on the review screen
    flow = api(o["officer"]).get(f"/api/v1/workflow/applications/{o['id']}/workflow/").json()
    assert [(q["answer"], q["answer_files"]) for q in flow["clarifications"]] == [
        ("The Z9 garage", [str(mine.pk)])
    ]
    again = api(o["citizen"]).post(url, {"answer": "twice"}, format="json")
    assert again.status_code == 422 and again.json()["code"] == "CLARIFICATION_NOT_FOUND"
    events = [
        e["event"] for e in api(o["citizen"]).get(f"{C}applications/{o['id']}/timeline/").json()
    ]
    assert "CLARIFIED" in events


def test_a_returned_application_can_get_new_documents_and_is_resubmitted(online, make_citizen):
    o = online
    approvals.return_for_correction(
        actor=o["officer"], task=o["task"], reason="Your NID copy is unreadable"
    )
    c = api(o["citizen"])
    detail = c.get(f"{C}applications/{o['id']}/").json()
    assert detail["state"] == "RETURNED" and detail["can_resubmit"] is True
    assert detail["return_reason"] == "Your NID copy is unreadable"
    assert detail["can_withdraw"] is False

    docs = f"{C}applications/{o['id']}/documents/"
    assert (
        c.post(
            docs,
            {"doc_type": "NID_COPY", "file_id": str(my_file(make_citizen()).pk)},
            format="json",
        ).status_code
        == 422
    )
    added = c.post(
        docs, {"doc_type": "NID_COPY", "file_id": str(my_file(o["citizen"]).pk)}, format="json"
    )
    assert added.status_code == 200
    assert (
        api(make_citizen())
        .post(f"{C}applications/{o['id']}/resubmit/", {}, format="json")
        .status_code
        == 404
    )
    back = c.post(
        f"{C}applications/{o['id']}/resubmit/", {"note": "Here is a clear copy"}, format="json"
    )
    assert back.status_code == 200 and back.json()["state"] == "UNDER_DSCC_VERIFICATION"
    assert back.json()["can_resubmit"] is False and back.json()["return_reason"] == ""
    fresh = ApprovalTask.objects.get(application_id=o["id"], status="PENDING")
    assert (
        fresh.step.role is not None and fresh.step.role.code == "officer"
    )  # restarted at the step that returned it
    twice = c.post(f"{C}applications/{o['id']}/resubmit/", {}, format="json")
    assert twice.status_code == 422 and twice.json()["code"] == "APPLICATION_NOT_RETURNED"
    assert (
        c.post(
            docs, {"doc_type": "PHOTO", "file_id": str(my_file(o["citizen"]).pk)}, format="json"
        ).status_code
        == 422
    )


def test_a_citizen_can_withdraw_only_until_the_fitness_fee_is_paid(online, make_citizen, world):
    """W5.1: withdrawing is possible while the application waits for its fitness fee; once a fee
    after the form is paid (here: the application is with the DSCC verification officer) it is
    refused."""
    citizen, early = submitted_online(make_citizen, world)
    assert api(citizen).get(f"{C}applications/{early}/").json()["can_withdraw"] is True
    o = online
    approvals.claim(actor=o["officer"], task=o["task"])
    detail = api(o["citizen"]).get(f"{C}applications/{o['id']}/").json()
    assert detail["state"] == "UNDER_DSCC_VERIFICATION" and detail["can_withdraw"] is False
    r = api(o["citizen"]).post(
        f"{C}applications/{o['id']}/withdraw/", {"reason": "x"}, format="json"
    )
    assert r.status_code == 422 and r.json()["code"] == "WITHDRAW_NOT_ALLOWED"
    ok = api(citizen).post(
        f"{C}applications/{early}/withdraw/", {"reason": "changed my mind"}, format="json"
    )
    assert ok.status_code == 200 and ok.json()["state"] == "WITHDRAWN"


def test_a_reviewer_can_mark_the_citizen_account_link_verified(
    online, django_capture_on_commit_callbacks
):
    o = online
    assert "CITIZEN_LINK_UNVERIFIED" in o["task"].application.flags
    assert o["citizen"].person_link_verified is False
    with django_capture_on_commit_callbacks(execute=True):
        approvals.verify_citizen_link(actor=o["officer"], application=o["task"].application)
    o["citizen"].refresh_from_db()
    assert o["citizen"].person_link_verified is True
    app = Application.objects.get(pk=o["id"])
    assert "CITIZEN_LINK_UNVERIFIED" not in app.flags  # the warning ends with its cause (I-34)
    # ... and so does the fitness one: this application is past the countersignature
    assert "MISSING_FITNESS" not in app.flags


def test_a_verified_nid_ends_the_nid_flag(online, django_capture_on_commit_callbacks):
    from apps.person.services import _nid_verified

    app = Application.objects.get(pk=online["id"])
    Application.objects.filter(pk=app.pk).update(flags=["NID_UNVERIFIED", "OVER_NID_LIMIT"])
    person = app.applicant_person
    assert person is not None
    with django_capture_on_commit_callbacks(execute=True):
        _nid_verified(person)
    app.refresh_from_db()
    assert app.flags == ["OVER_NID_LIMIT"]


def test_the_tracker_is_the_owners_and_carries_no_officer_data(online, make_citizen):
    """W5.1: ``/citizen/applications/{id}/tracker/`` — another citizen gets 404; the owner sees
    the steps, history and next action but no officer names, notes, roles or checks."""
    o = online
    url = f"{C}applications/{o['id']}/tracker/"
    other = citizen_with_profile(make_citizen)
    assert api(other).get(url).status_code == 404
    assert api(o["officer"]).get(url).status_code == 403  # staff: no citizen access
    r = api(o["citizen"]).get(url)
    assert r.status_code == 200
    body = r.json()
    assert body["state"] == "UNDER_DSCC_VERIFICATION" and body["next_action"]["en"]
    assert body["clock"]["legal_due_on"] and body["clock"]["sla_days"] > 0
    assert "checks" not in body
    assert all("role_code" not in s for s in body["steps"])
    assert all(not ({"actor", "note", "previous_state"} & set(h)) for h in body["history"])
    text = r.content.decode()
    assert "dscc.admin@dscc.local" not in text and "rev@dscc.local" not in text  # no officers
