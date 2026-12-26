# ruff: noqa: F811
"""P3.5: appeals: window, rank rule, UPHELD / OVERTURNED, one per application, API, letters."""

import io
from datetime import timedelta

import pytest
import time_machine
from django.utils import timezone
from pypdf import PdfReader
from rest_framework.test import APIClient

from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import EventLog
from apps.fleet.tests.factories import make_zone
from apps.workflow import appeals, approvals, letters
from apps.workflow.models import Appeal
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    open_task,
    person,
    senior_role,
    verify_docs,
    world,
)
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_limits import approved_up_to_final, owner_of
from apps.workflow.tests.test_rejection import REASON_BN, REASON_EN

pytestmark = pytest.mark.django_db
A = "/api/v1/workflow/appeals/"
C = "/api/v1/citizen/"


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def case(world, person, django_capture_on_commit_callbacks):
    owner = owner_of(world, "app")
    app, _ = approved_up_to_final(world, person, django_capture_on_commit_callbacks, owner)
    approver = person("cro")
    approvals.reject(
        actor=approver, task=open_task(app, "cro"), reason_bn=REASON_BN, reason_en=REASON_EN
    )
    app.refresh_from_db()
    return {"app": app, "owner": owner, "cro": approver, "world": world}


def citizen(django_user_model, owner):
    return django_user_model.objects.create_user(
        f"c{owner.pk}@example.com", None, user_type="CITIZEN", person=owner
    )


def file(case, django_user_model, grounds="The documents were complete."):
    user = citizen(django_user_model, case["owner"])
    return appeals.file_appeal(actor=user, application=case["app"], grounds=grounds), user


# ------------------------------------------------------------------ filing


def test_filing_moves_the_application_to_appealed_and_records_everything(case, django_user_model):
    appeal, _ = file(case, django_user_model)
    app = case["app"]
    app.refresh_from_db()
    assert app.state == "APPEALED" and appeal.appeal_no.startswith("APL-")
    assert appeal.deadline_on == letters.appeal_deadline(app) and appeal.filed_by_user is None
    assert appeal.rejected_by == case["cro"] and not appeal.decision
    assert app.events.filter(event="APPEALED").exists()
    assert "application.appealed" in EventLog.objects.values_list("code", flat=True)


def test_the_deadline_day_is_allowed_and_the_next_day_is_refused(case, django_user_model):
    deadline = letters.appeal_deadline(case["app"])
    user = citizen(django_user_model, case["owner"])
    with time_machine.travel(f"{deadline + timedelta(days=1)} 10:00:00+06:00", tick=False):
        with pytest.raises(BusinessRuleError) as late:
            appeals.file_appeal(actor=user, application=case["app"], grounds="late")
        assert late.value.code == "APPEAL_WINDOW_CLOSED"
    with time_machine.travel(f"{deadline} 23:30:00+06:00", tick=False):
        assert appeals.file_appeal(actor=user, application=case["app"], grounds="on time")


def test_only_a_rejected_application_with_grounds_and_no_earlier_appeal(
    case, django_user_model, world, person
):
    user = citizen(django_user_model, case["owner"])
    with pytest.raises(BusinessRuleError) as e:
        appeals.file_appeal(actor=user, application=case["app"], grounds="  ")
    assert e.value.code == "APPEAL_GROUNDS_REQUIRED"
    appeals.file_appeal(actor=user, application=case["app"], grounds="first")
    with pytest.raises(ConflictError) as again:
        appeals.file_appeal(actor=user, application=case["app"], grounds="second")
    assert again.value.code == "APPEAL_EXISTS"


def test_someone_elses_file_cannot_be_attached(case, django_user_model):
    from apps.workflow.tests.factories import app_file

    user = citizen(django_user_model, case["owner"])
    stranger_file = app_file()  # uploaded by nobody
    with pytest.raises(BusinessRuleError) as e:
        appeals.file_appeal(
            actor=user, application=case["app"], grounds="x", file_ids=[stranger_file.pk]
        )
    assert e.value.code == "APPEAL_FILE_INVALID"


# ------------------------------------------------------------------ deciding: the rank rule


def test_a_peer_or_a_junior_cannot_decide_but_a_senior_can(
    case, django_user_model, person, senior_role
):
    from apps.iam import access
    from apps.iam.models import UserRole

    appeal, _ = file(case, django_user_model)
    peer = person("cro")  # same rank as the rejecter
    assert not appeals.can_decide(peer, appeal)
    with pytest.raises(BusinessRuleError) as e:
        appeals.decide_appeal(actor=peer, appeal=appeal, decision="UPHELD", note="same rank")
    assert e.value.code == "APPEAL_RANK_TOO_LOW"
    with pytest.raises(BusinessRuleError) as no_perm:  # a reviewer lacks the permission
        appeals.decide_appeal(actor=person("officer"), appeal=appeal, decision="UPHELD", note="x")
    assert no_perm.value.code == "APPEAL_NOT_ALLOWED"
    with pytest.raises(BusinessRuleError):  # even the rejecter cannot decide their own rejection
        appeals.decide_appeal(actor=case["cro"], appeal=appeal, decision="UPHELD", note="me")
    senior = person("cro")
    UserRole.objects.create(
        user=senior, role=senior_role, scope_type="OP_ZONE", scope_ids=[case["world"].zone.pk]
    )
    access.bump_user_version(senior.pk)
    assert appeals.can_decide(senior, appeal)


def test_admin_holds_the_permission_and_outranks_an_approver(case, django_user_model, person):
    appeal, _ = file(case, django_user_model)
    admin = person("dscc_admin")
    assert appeals.can_decide(admin, appeal)


# ------------------------------------------------------------------ deciding: the outcomes


def test_upheld_is_final(case, django_user_model, person, object_store):
    appeal, user = file(case, django_user_model)
    admin = person("dscc_admin")
    done = appeals.decide_appeal(
        actor=admin, appeal=appeal, decision="UPHELD", note="The rejection was correct."
    )
    app = case["app"]
    app.refresh_from_db()
    assert done.decision == "UPHELD" and done.decided_by == admin and done.decided_at
    assert app.state == "REJECTED"
    assert not app.approval_tasks.filter(status="PENDING").exists()
    with pytest.raises(ConflictError) as twice:
        appeals.decide_appeal(actor=admin, appeal=done, decision="OVERTURNED", note="changed mind")
    assert twice.value.code == "APPEAL_DECIDED"
    with pytest.raises(ConflictError):  # no second appeal
        appeals.file_appeal(actor=user, application=app, grounds="again")
    # the officer's page knows of it, so it offers no second one (B-147)
    seen = api(admin).get(f"/api/v1/workflow/applications/{app.pk}/").json()["appeal"]
    assert (seen["appeal_no"], seen["decision"]) == (appeal.appeal_no, "UPHELD")
    assert app.events.filter(event="APPEAL_DECIDED").exists()
    assert "appeal.decided" in EventLog.objects.values_list("code", flat=True)


def test_overturned_reopens_the_final_step_for_a_different_approver(
    case, django_user_model, person, senior_role, django_capture_on_commit_callbacks
):
    appeal, _ = file(case, django_user_model)
    other = person("cro")  # another eligible approver in the zone
    admin = person("dscc_admin")
    done = appeals.decide_appeal(
        actor=admin, appeal=appeal, decision="OVERTURNED", note="The documents were complete."
    )
    app = case["app"]
    app.refresh_from_db()
    assert done.decision == "OVERTURNED" and app.state == "AWAITING_FINAL_APPROVAL"
    assert app.decision == ""
    task = open_task(app, "cro")
    assert task is not None and task.excluded_user == case["cro"]
    from apps.workflow import engine

    assert not engine.can_act(case["cro"], task)  # not the one who rejected
    assert engine.can_act(other, task)
    from apps.workflow import approval_selectors

    # the one who rejected does not get it to take (it is only visible in their "all" tab)
    assert not approval_selectors.visible_tasks(case["cro"], "unclaimed").filter(pk=task.pk)
    assert approval_selectors.visible_tasks(other, "unclaimed").filter(pk=task.pk).exists()
    verify_docs(app)
    with django_capture_on_commit_callbacks(execute=True):
        approved = approvals.approve(actor=other, task=task, comment="ok", limit_acknowledged=True)
    app.refresh_from_db()
    assert approved.status == "APPROVED" and app.state == "REGISTERED"


def test_overturned_without_another_approver_reopens_unrestricted_and_says_so(
    case, django_user_model, person
):
    appeal, _ = file(case, django_user_model)
    done = appeals.decide_appeal(
        actor=person("dscc_admin"), appeal=appeal, decision="OVERTURNED", note="Reconsider."
    )
    task = open_task(case["app"], "cro")
    assert task.excluded_user is None and "No other eligible approver" in done.decision_note


def test_the_decision_letter_names_the_outcome_in_bangla(
    case, django_user_model, person, object_store, pdf_html
):
    appeal, _ = file(case, django_user_model)
    done = appeals.decide_appeal(
        actor=person("dscc_admin"), appeal=appeal, decision="UPHELD", note="Rejection stands."
    )
    appeals.generate_letter(done.pk)
    done.refresh_from_db()
    pages = PdfReader(io.BytesIO(object_store[done.letter_file.object_key])).pages
    text = " ".join(" ".join(p.extract_text().split()) for p in pages)
    page = pdf_html("appeal_letter")
    assert done.appeal_no in text and "প্রত্যাখ্যান বহাল" in page and "Rejection stands." in page
    assert "চূড়ান্ত" in page and "REJECTION UPHELD" not in page  # ADR-X89


# ------------------------------------------------------------------ API


def test_the_officer_inbox_is_scoped_and_needs_the_permission(case, django_user_model, person):
    appeal, _ = file(case, django_user_model)
    admin = api(person("dscc_admin"))
    rows = admin.get(A, {"status": "pending"}).json()["results"]
    assert [r["appeal_no"] for r in rows] == [appeal.appeal_no]
    assert rows[0]["can_decide"] is True and rows[0]["reason_en"] == REASON_EN
    assert api(person("officer")).get(A).status_code == 403
    elsewhere = api(person("dscc_admin", zone=make_zone("Z1", "ক", "KA")))
    assert elsewhere.get(A).json()["results"] == []
    assert elsewhere.get(f"{A}{appeal.pk}/").status_code == 404
    out = admin.post(
        f"{A}{appeal.pk}/decide/", {"decision": "UPHELD", "note": "Final."}, format="json"
    )
    assert out.status_code == 200 and out.json()["decision"] == "UPHELD"
    assert (
        admin.post(
            f"{A}{appeal.pk}/decide/", {"decision": "UPHELD", "note": "x"}, format="json"
        ).status_code
        == 409
    )
    assert admin.get(A, {"status": "decided"}).json()["count"] == 1


def test_counter_staff_can_file_an_appeal_for_the_applicant(case, person):
    operator = api(person("data_entry_operator"))
    url = f"/api/v1/workflow/applications/{case['app'].pk}/appeal/"
    out = operator.post(url, {"grounds": "Walk-in appeal."}, format="json")
    assert out.status_code == 201 and out.json()["appeal_no"].startswith("APL-")
    assert Appeal.objects.get().filed_by_user is not None
    assert operator.post(url, {"grounds": "again"}, format="json").status_code == 409


def test_the_citizen_sees_the_deadline_files_the_appeal_and_reads_the_outcome(
    case, django_user_model, person, object_store
):
    owner_user = citizen(django_user_model, case["owner"])
    url = f"{C}applications/{case['app'].pk}/appeal/"
    state = api(owner_user).get(url).json()
    assert (
        state["can_appeal"] is True
        and state["deadline"] == letters.appeal_deadline(case["app"]).isoformat()
    )
    assert state["appeal"] is None
    case["app"].refresh_from_db()
    assert state["reason_bn"] == case["app"].decision_reason_bn != ""
    assert state["reason_en"] == case["app"].decision_reason_en != ""
    filed = api(owner_user).post(url, {"grounds": "Please reconsider."}, format="json")
    assert filed.status_code == 201 and filed.json()["appeal"]["appeal_no"].startswith("APL-")
    assert filed.json()["can_appeal"] is False
    assert api(owner_user).post(url, {"grounds": "again"}, format="json").status_code == 409
    appeal = Appeal.objects.get()
    done = appeals.decide_appeal(
        actor=person("dscc_admin"), appeal=appeal, decision="UPHELD", note="Final decision."
    )
    appeals.generate_letter(done.pk)
    after = api(owner_user).get(url).json()["appeal"]
    assert after["decision"] == "UPHELD" and after["has_letter"] and after["decision_note"]
    link = api(owner_user).get(f"{C}applications/{case['app'].pk}/letters/appeal/")
    assert link.status_code == 200 and link.json()["url"].startswith("https://files.test/")
    stranger = django_user_model.objects.create_user("s@example.com", None, user_type="CITIZEN")
    assert api(stranger).get(url).status_code == 404
    assert api(stranger).post(url, {"grounds": "x"}, format="json").status_code == 404
    assert (
        api(owner_user).get(f"{C}applications/{case['app'].pk}/letters/other/").status_code == 404
    )


def test_an_overturned_appeal_gives_a_full_new_decision_period(case, django_user_model, person):
    """The human, 2026-12-22: the 30-working-day clock restarts when an appeal is overturned."""
    import time_machine

    from apps.core import calendar, rules

    app = case["app"]
    app.refresh_from_db()
    first_due = app.legal_due_on
    assert first_due is not None
    appeal, _ = file(case, django_user_model)
    with time_machine.travel("2027-02-01 10:00 +06:00", tick=False):
        appeals.decide_appeal(
            actor=person("dscc_admin"), appeal=appeal, decision="OVERTURNED", note="complete"
        )
        app.refresh_from_db()
        today = timezone.localdate()
        assert app.formally_received_on == today
        assert app.legal_due_on == calendar.add_working_days(
            today, rules.int_("DECISION_SLA_WD", today)
        )
    assert app.legal_due_on != first_due
    assert app.decision_warned_days is None and app.decision_overdue_notified is False


def test_an_upheld_appeal_leaves_the_clock_alone(case, django_user_model, person):
    app = case["app"]
    app.refresh_from_db()
    before = (app.formally_received_on, app.legal_due_on)
    appeal, _ = file(case, django_user_model)
    appeals.decide_appeal(
        actor=person("dscc_admin"), appeal=appeal, decision="UPHELD", note="rightly rejected"
    )
    app.refresh_from_db()
    assert (app.formally_received_on, app.legal_due_on) == before
