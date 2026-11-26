import pytest
from django.core.management import call_command

from apps.iam import access
from apps.iam.enums import ScopeType
from apps.iam.models import Role, UserRole
from apps.workflow import approvals
from apps.workflow.models import ApprovalTask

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
        role=Role.objects.get(code="verification_officer"),
        scope_type=ScopeType.OP_ZONE,
        scope_ids=[world.zone.pk],
    )
    access.bump_user_version(user.pk)
    return user


@pytest.fixture
def online(make_citizen, world, reviewer):
    """A submitted online application waiting for the reviewer."""
    citizen = citizen_with_profile(make_citizen)
    app_id, _ = start(citizen)
    c = api(citizen)
    fill(c, app_id, world, citizen)
    c.post(f"{C}applications/{app_id}/submit/")
    done = c.post(f"{C}applications/{app_id}/mock-pay-form-fee/").json()
    assert done["state"] == "SUBMITTED"
    task = ApprovalTask.objects.get(application_id=app_id, status="PENDING")
    return {"citizen": citizen, "id": app_id, "task": task, "verification_officer": reviewer}


def test_a_question_reaches_the_citizen_who_answers_and_the_clock_restarts(online, make_citizen):
    o = online
    item = approvals.request_clarification(
        actor=o["verification_officer"], task=o["task"], question="Which garage do you use?"
    )
    detail = api(o["citizen"]).get(f"{C}applications/{o['id']}/").json()
    assert detail["state"] == "IN_REVIEW"
    assert [q["question"] for q in detail["open_clarifications"]] == ["Which garage do you use?"]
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
    o["task"].refresh_from_db()
    assert o["task"].paused_at is None
    again = api(o["citizen"]).post(url, {"answer": "twice"}, format="json")
    assert again.status_code == 422 and again.json()["code"] == "CLARIFICATION_NOT_FOUND"
    events = [
        e["event"] for e in api(o["citizen"]).get(f"{C}applications/{o['id']}/timeline/").json()
    ]
    assert "CLARIFIED" in events


def test_a_returned_application_can_get_new_documents_and_is_resubmitted(online, make_citizen):
    o = online
    approvals.return_for_correction(
        actor=o["verification_officer"], task=o["task"], reason="Your NID copy is unreadable"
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
    assert back.status_code == 200 and back.json()["state"] == "SUBMITTED"
    assert back.json()["can_resubmit"] is False and back.json()["return_reason"] == ""
    fresh = ApprovalTask.objects.get(application_id=o["id"], status="PENDING")
    assert (
        fresh.step.role is not None and fresh.step.role.code == "verification_officer"
    )  # restarted at the step that returned it
    twice = c.post(f"{C}applications/{o['id']}/resubmit/", {}, format="json")
    assert twice.status_code == 422 and twice.json()["code"] == "APPLICATION_NOT_RETURNED"
    assert (
        c.post(
            docs, {"doc_type": "PHOTO", "file_id": str(my_file(o["citizen"]).pk)}, format="json"
        ).status_code
        == 422
    )


def test_a_citizen_can_still_withdraw_until_an_officer_acts(online):
    o = online
    assert api(o["citizen"]).get(f"{C}applications/{o['id']}/").json()["can_withdraw"] is True
    approvals.claim(
        actor=o["verification_officer"], task=o["task"]
    )  # the first officer touch: now IN_REVIEW
    detail = api(o["citizen"]).get(f"{C}applications/{o['id']}/").json()
    assert detail["state"] == "IN_REVIEW" and detail["can_withdraw"] is False
    r = api(o["citizen"]).post(
        f"{C}applications/{o['id']}/withdraw/", {"reason": "x"}, format="json"
    )
    assert r.status_code == 422 and r.json()["code"] == "WITHDRAW_NOT_ALLOWED"


def test_a_reviewer_can_mark_the_citizen_account_link_verified(online):
    o = online
    assert o["citizen"].person_link_verified is False
    approvals.verify_citizen_link(
        actor=o["verification_officer"], application=o["task"].application
    )
    o["citizen"].refresh_from_db()
    assert o["citizen"].person_link_verified is True
