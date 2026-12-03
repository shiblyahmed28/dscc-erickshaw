"""X3.4: committees and seats, the COMMITTEE workflow stage, votes, quorum, the chair's
decision (approve, reject, return, appeal), the member-secretary's work and the minutes."""

from datetime import timedelta
from typing import Any

import pytest
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core import pdf
from apps.core import settings_services as setting
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, File
from apps.finance import invoices
from apps.licensing import committee_documents, committees
from apps.licensing.enums import AppointmentStatus, RoundStatus
from apps.licensing.models import Appointment, CommitteeRound, CommitteeVote
from apps.manufacturing.tests.factories import make_file
from apps.person.tests.factories import make_person
from apps.workflow import (
    appeals,
    approval_policies,
    approvals,
    engine,
    licence_apps,
    required_documents,
    transitions,
)
from apps.workflow.enums import (
    LICENCE_TYPES,
    ApplicationKind,
    ApplicationState,
    ApplicationType,
    Decision,
    StageKind,
    StepStatus,
)
from apps.workflow.models import (
    Application,
    ApplicationDocument,
    ApprovalPolicy,
    ApprovalStep,
)

pytestmark = pytest.mark.django_db
S = ApplicationState
REFUSAL = "মডেলের ব্রেক পরীক্ষার কাগজ গ্রহণযোগ্য নয়।"


def committee_policy(second: bool = False) -> ApprovalPolicy:
    ApprovalPolicy.objects.filter(application_type=ApplicationType.MODEL_APPROVAL).update(
        is_active=False
    )
    policy = ApprovalPolicy.objects.create(
        application_type=ApplicationType.MODEL_APPROVAL, name_bn="ক", name_en="Committee chain"
    )
    stages = [("COMMITTEE_DOCUMENTS", S.VISIT_SCHEDULED if second else S.AWAITING_ISSUE)]
    if second:
        stages.append(("COMMITTEE_POST_VISIT", S.AWAITING_ISSUE))
    for number, (code, done) in enumerate(stages, start=1):
        ApprovalStep.objects.create(
            policy=policy,
            step_no=number,
            name_bn="কমিটি",
            name_en="Committee",
            code=code,
            stage_kind=StageKind.COMMITTEE,
            organisation_kind="COMMITTEE",
            done_state=done,
        )
    return policy


def submitted(actor: Any, *, second: bool = False) -> Application:
    """A submitted model approval whose chain is one (or two) committee stages."""
    committee_policy(second)
    n = Application.objects.count() + 1
    app = Application.objects.create(
        application_no=f"MDA-T-{n:05d}",
        type=ApplicationType.MODEL_APPROVAL,
        kind=ApplicationKind.MODEL_APPROVAL,
        state=S.SUBMITTED,
        submitted_at=timezone.now(),
        applicant_person=make_person(actor, name_bn="শিরিন আক্তার", name_en=f"SHIRIN {n}"),
        form_data={"licence": {"kind": "MODEL"}},
    )
    with transaction.atomic():
        assert engine.start_workflow(app=app, actor=actor)
    app.refresh_from_db()
    return app


def attach_required(actor: Any, app: Application) -> None:
    for doc in required_documents.documents_for(app.type):
        if doc.required:
            ApplicationDocument.objects.create(
                application=app,
                doc_type=doc.doc_type,
                subtype=doc.subtype,
                file=make_file(actor),
            )


def round_of(app: Application) -> CommitteeRound:
    return CommitteeRound.objects.filter(application=app).order_by("-number")[0]


def vote_all(round_: CommitteeRound, *users: Any, choice: str = "APPROVE", remarks: str = ""):
    for user in users:
        committees.vote(actor=user, round=round_, choice=choice, remarks=remarks)


def code_of(call: Any) -> str:
    with pytest.raises(BusinessRuleError) as err:
        call()
    return err.value.code


# ------------------------------------------------------------------ the whole path


def test_three_members_vote_the_chair_decides_and_the_minutes_list_every_vote(
    rbac_admin, trio, monkeypatch, django_capture_on_commit_callbacks
):
    made: list[str] = []
    monkeypatch.setattr(
        "apps.licensing.tasks.make_committee_minutes.delay", lambda pk: made.append(str(pk))
    )
    _, chair, secretary, member = trio
    app = submitted(rbac_admin)
    assert app.state == S.UNDER_COMMITTEE_REVIEW
    round_ = round_of(app)
    assert (round_.status, round_.purpose, round_.number) == ("OPEN", "DOCUMENTS", 1)

    vote_all(round_, chair, secretary)
    committees.vote(actor=member, round=round_, choice="REJECT", remarks="ব্রেক দুর্বল")
    with django_capture_on_commit_callbacks(execute=True):
        committees.decide(actor=chair, round=round_, decision="APPROVE")

    round_.refresh_from_db()
    app.refresh_from_db()
    assert (round_.status, round_.decision, round_.decided_by) == ("DECIDED", "APPROVE", chair)
    assert app.state == S.AWAITING_ISSUE and app.decision == Decision.APPROVED
    assert app.workflow_steps.get().status == StepStatus.DONE
    assert made == [str(round_.pk)]
    context = committee_documents.context(round_)
    assert [(m["name_en"], m["choice_en"]) for m in context["members"]] == [
        ("chair", "Approve"),
        ("secretary", "Approve"),
        ("member", "Reject"),
    ]
    assert context["members"][2]["remarks"] == "ব্রেক দুর্বল"
    body = pdf.render_bytes(committee_documents.TEMPLATE, context)
    assert body.startswith(b"%PDF") and len(body) > 10_000
    entry = AuditLog.objects.get(entity="licensing.committee_round", action="APPROVE")
    assert entry.after is not None
    assert entry.after["counts"] == {"APPROVE": 2, "REJECT": 1, "RETURN": 0}


def test_the_second_stage_opens_a_second_round(rbac_admin, trio):
    _, chair, secretary, _ = trio
    app = submitted(rbac_admin, second=True)
    first = round_of(app)
    vote_all(first, chair, secretary)
    committees.decide(actor=chair, round=first, decision="APPROVE")
    app.refresh_from_db()
    second = round_of(app)
    assert (second.number, second.purpose, second.status) == (2, "POST_VISIT", "OPEN")
    assert app.decision == "" and not second.votes.exists()


# ------------------------------------------------------------------ voting


def test_only_sitting_members_vote_once_each_and_may_change_until_the_decision(
    rbac_admin, trio, person_of
):
    _, chair, secretary, member = trio
    app = submitted(rbac_admin)
    round_ = round_of(app)
    stranger = person_of("stranger")
    assert code_of(lambda: committees.vote(actor=stranger, round=round_, choice="APPROVE")) == (
        "ROUND_NOT_MEMBER"
    )
    assert code_of(lambda: committees.vote(actor=rbac_admin, round=round_, choice="APPROVE")) == (
        "ROUND_NOT_MEMBER"  # an administrator has the right but no seat
    )
    committees.vote(actor=member, round=round_, choice="APPROVE")
    committees.vote(actor=member, round=round_, choice="RETURN", remarks="নকশা দিন")
    row = CommitteeVote.objects.get(round=round_)
    assert (row.member, row.choice, row.remarks) == (member, "RETURN", "নকশা দিন")
    changed = AuditLog.objects.get(entity="licensing.committee_vote", action="UPDATE")
    assert changed.before is not None and changed.after is not None
    assert changed.before["choice"] == "APPROVE" and changed.after["choice"] == "RETURN"

    vote_all(round_, chair, secretary)
    committees.decide(actor=chair, round=round_, decision="APPROVE")
    assert code_of(lambda: committees.vote(actor=member, round=round_, choice="APPROVE")) == (
        "ROUND_NOT_OPEN"
    )
    assert (
        code_of(lambda: committees.decide(actor=chair, round=round_, decision="APPROVE"))
        == "ROUND_NOT_OPEN"
    )


@pytest.mark.parametrize("choice", ["REJECT", "RETURN"])
def test_a_vote_against_needs_remarks(rbac_admin, trio, choice):
    round_ = round_of(submitted(rbac_admin))
    assert (
        code_of(lambda: committees.vote(actor=trio[3], round=round_, choice=choice, remarks="  "))
        == "VOTE_REMARKS_REQUIRED"
    )


def test_the_quorum_is_a_setting_of_whole_members(rbac_admin, trio):
    _, chair, secretary, member = trio
    round_ = round_of(submitted(rbac_admin))
    committees.vote(actor=member, round=round_, choice="APPROVE")
    numbers = committees.tally(round_)  # 50 % of 3 members is 2 whole members
    assert (numbers["needed"], numbers["voted"], numbers["met"]) == (2, 1, False)
    assert (
        code_of(lambda: committees.decide(actor=chair, round=round_, decision="APPROVE"))
        == "QUORUM_NOT_MET"
    )
    setting.change_setting(actor=rbac_admin, key="COMMITTEE_QUORUM_PERCENT", value=100)
    vote_all(round_, secretary)
    assert (
        code_of(lambda: committees.decide(actor=chair, round=round_, decision="APPROVE"))
        == "QUORUM_NOT_MET"
    )
    vote_all(round_, chair)
    decided = committees.decide(actor=chair, round=round_, decision="APPROVE")
    assert decided.summary["percent"] == 100 and decided.summary["needed"] == 3


def test_a_vote_of_someone_who_left_is_kept_but_not_counted(rbac_admin, trio):
    committee, chair, secretary, member = trio
    round_ = round_of(submitted(rbac_admin))
    vote_all(round_, member, secretary)
    committees.end_member(
        actor=rbac_admin, membership=committee.memberships.get(user=member, to_at__isnull=True)
    )
    numbers = committees.tally(round_)
    assert (numbers["members"], numbers["voted"]) == (2, 1)
    vote_all(round_, chair)
    decided = committees.decide(actor=chair, round=round_, decision="APPROVE")
    left = [m for m in decided.summary["list"] if not m["counted"]]
    assert [(m["name"]["en"], m["choice"]) for m in left] == [("member", "APPROVE")]
    assert code_of(lambda: committees.vote(actor=member, round=round_, choice="APPROVE")) == (
        "ROUND_NOT_OPEN"
    )


def test_only_the_chair_decides(rbac_admin, trio, person_of):
    _, chair, secretary, member = trio
    round_ = round_of(submitted(rbac_admin))
    vote_all(round_, chair, secretary, member)
    other_chair = person_of("otherchair", "committee_chair")  # the right, no seat
    for user in (secretary, member, other_chair, rbac_admin):
        assert (
            code_of(
                lambda user=user: committees.decide(actor=user, round=round_, decision="APPROVE")
            )
            == "ROUND_NOT_MEMBER"
        )


@pytest.mark.parametrize(
    "votes,decision,needs_remarks",
    [
        (("APPROVE", "APPROVE", "APPROVE"), "APPROVE", False),
        (("APPROVE", "APPROVE", "REJECT"), "APPROVE", False),
        (("APPROVE", "REJECT", "REJECT"), "APPROVE", True),  # against the majority
        (("APPROVE", "REJECT", "RETURN"), "APPROVE", True),  # no majority
        (("APPROVE", "APPROVE", "APPROVE"), "RETURN", True),
        (("REJECT", "REJECT", "REJECT"), "REJECT", True),
    ],
)
def test_when_the_chair_must_give_remarks(rbac_admin, trio, votes, decision, needs_remarks):
    _, chair, secretary, member = trio
    round_ = round_of(submitted(rbac_admin))
    for user, choice in zip((chair, secretary, member), votes, strict=True):
        committees.vote(actor=user, round=round_, choice=choice, remarks="কারণ")
    if needs_remarks:
        assert (
            code_of(lambda: committees.decide(actor=chair, round=round_, decision=decision))
            == "DECISION_REMARKS_REQUIRED"
        )
        committees.decide(actor=chair, round=round_, decision=decision, remarks=REFUSAL)
    else:
        committees.decide(actor=chair, round=round_, decision=decision)
    assert round_of(round_.application).decision == decision


# ------------------------------------------------------------------ return, reject, appeal


def test_a_return_sends_it_back_and_the_resubmission_opens_a_new_round(rbac_admin, trio):
    _, chair, secretary, member = trio
    app = submitted(rbac_admin)
    first = round_of(app)
    vote_all(first, chair, secretary, member, choice="RETURN", remarks="নকশা দিন")
    committees.decide(actor=chair, round=first, decision="RETURN", remarks="নকশা সংযুক্ত করুন")
    app.refresh_from_db()
    assert app.state == S.RETURNED
    history = app.status_history.order_by("-at", "-id").first()
    assert history is not None and history.note == "নকশা সংযুক্ত করুন"

    # X5.1: a resubmission needs the required papers, whoever sends it
    assert code_of(lambda: approvals.resubmit(actor=rbac_admin, application=app)) == (
        "DOCUMENTS_MISSING"
    )
    attach_required(rbac_admin, app)
    approvals.resubmit(actor=rbac_admin, application=app)
    app.refresh_from_db()
    second = round_of(app)
    assert app.state == S.UNDER_COMMITTEE_REVIEW
    assert (second.number, second.status) == (2, "OPEN") and not second.votes.exists()
    first.refresh_from_db()
    assert first.status == "DECIDED" and first.votes.count() == 3  # history stays


def test_a_rejection_refuses_the_application_and_an_appeal_reopens_a_round(
    rbac_admin, trio, django_user_model
):
    _, chair, secretary, member = trio
    app = submitted(rbac_admin)
    first = round_of(app)
    vote_all(first, chair, secretary, member, choice="REJECT", remarks=REFUSAL)
    assert (
        code_of(lambda: committees.decide(actor=chair, round=first, decision="REJECT", remarks="না"))
        == "COMMITTEE_REJECT_REASON"
    )
    committees.decide(actor=chair, round=first, decision="REJECT", remarks=REFUSAL)
    app.refresh_from_db()
    assert app.state == S.REJECTED and app.decision == Decision.REJECTED
    assert app.decision_reason_bn == REFUSAL == app.decision_reason_en
    assert appeals.rejecting_user(app) == chair

    appeal = appeals.file_appeal(actor=rbac_admin, application=app, grounds="পুনর্বিবেচনা চাই")
    appeals.decide_appeal(actor=rbac_admin, appeal=appeal, decision="OVERTURNED", note="আবার দেখুন")
    app.refresh_from_db()
    second = round_of(app)
    assert app.state == S.UNDER_COMMITTEE_REVIEW
    assert (second.number, second.status) == (2, "OPEN")
    assert not app.approval_tasks.exists()  # a committee stage never makes an officer task


def test_a_withdrawn_application_cancels_the_open_round(rbac_admin, trio):
    app = submitted(rbac_admin)
    round_ = round_of(app)
    with transaction.atomic():
        locked = Application.objects.select_for_update().get(pk=app.pk)
        engine.cancel_workflow(locked)
        transitions.set_state(locked, S.WITHDRAWN, actor=rbac_admin)
    round_.refresh_from_db()
    assert round_.status == RoundStatus.CANCELLED
    assert code_of(lambda: committees.vote(actor=trio[3], round=round_, choice="APPROVE")) == (
        "ROUND_NOT_OPEN"
    )


# ------------------------------------------------------------------ committees and seats


def test_a_round_waits_for_a_committee(rbac_admin, person_of):
    app = submitted(rbac_admin)
    round_ = round_of(app)
    assert round_.committee is None and round_.status == "OPEN"
    user = person_of("early")
    assert code_of(lambda: committees.vote(actor=user, round=round_, choice="APPROVE")) == (
        "ROUND_NO_COMMITTEE"
    )
    committees.save_committee(
        actor=rbac_admin, name_bn="অন্য", name_en="Maker committee", purpose="MANUFACTURER"
    )
    assert round_of(app).committee is None  # another purpose
    made = committees.save_committee(
        actor=rbac_admin, name_bn="মডেল কমিটি", name_en="Model committee", purpose="MODEL"
    )
    assert round_of(app).committee == made


def test_one_active_committee_per_purpose_and_open_rounds_keep_it_active(rbac_admin, trio):
    committee = trio[0]
    assert (
        code_of(
            lambda: committees.save_committee(
                actor=rbac_admin, name_bn="খ", name_en="B", purpose="MODEL"
            )
        )
        == "COMMITTEE_PURPOSE_TAKEN"
    )
    submitted(rbac_admin)
    assert (
        code_of(
            lambda: committees.save_committee(
                actor=rbac_admin, committee=committee, is_active=False
            )
        )
        == "COMMITTEE_HAS_OPEN_ROUNDS"
    )
    committee.refresh_from_db()
    assert committee.is_active
    assert (
        code_of(
            lambda: committees.save_committee(
                actor=rbac_admin, committee=committee, purpose="MANUFACTURER"
            )
        )
        == "COMMITTEE_PURPOSE_FIXED"
    )


def test_seats_one_chair_one_secretary_and_only_with_the_rights(
    rbac_admin, trio, person_of, django_user_model
):
    committee, chair, _, member = trio
    add = committees.add_member
    extra = person_of("extra", "committee_chair")
    for role in ("CHAIR", "SECRETARY"):
        assert (
            code_of(
                lambda role=role: add(
                    actor=rbac_admin, committee=committee, user_id=extra.pk, role=role
                )
            )
            == "COMMITTEE_SEAT_TAKEN"
        )
    assert (
        code_of(
            lambda: add(actor=rbac_admin, committee=committee, user_id=member.pk, role="MEMBER")
        )
        == "COMMITTEE_SEAT_TAKEN"
    )
    committees.end_member(actor=rbac_admin, membership=committee.memberships.get(user=chair))
    plain = person_of("plain")  # committee_member cannot chair
    assert (
        code_of(lambda: add(actor=rbac_admin, committee=committee, user_id=plain.pk, role="CHAIR"))
        == "COMMITTEE_USER_INVALID"
    )
    without = django_user_model.objects.create_user("no@dscc.local", "pw", user_type="STAFF")
    assert (
        code_of(
            lambda: add(actor=rbac_admin, committee=committee, user_id=without.pk, role="MEMBER")
        )
        == "COMMITTEE_USER_INVALID"
    )
    seat = committee.memberships.get(user=chair)  # ended, never deleted
    assert seat.to_at is not None
    assert code_of(lambda: committees.end_member(actor=rbac_admin, membership=seat)) == (
        "COMMITTEE_SEAT_ENDED"
    )


def test_who_may_hold_a_committee_role(rbac_admin, person_of, django_user_model):
    for org in ("COMMITTEE", "DSCC", "POLICE"):
        person_of(f"ok_{org.lower()}", org=org)
    for org in ("CITIZEN", "TREASURY"):
        with pytest.raises(IntegrityError), transaction.atomic():
            person_of(f"no_{org.lower()}", org=org)
    with pytest.raises(IntegrityError), transaction.atomic():
        person_of("mixed", "cro", org="COMMITTEE")  # a Committee user holds no DSCC role


def chain(number_of: dict[str, dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """A good licence chain with a committee stage: SUBMIT, COMMITTEE, ISSUE. ``number_of``
    changes the stage of that code."""
    base = {"name_bn": "ক", "name_en": "A", "role": None, "mode": "ANY_ONE", "sla_working_days": 5}
    steps = [
        {
            "step_no": 1,
            "code": "SUBMIT",
            "stage_kind": "TASK",
            "organisation_kind": "CITIZEN",
            "done_state": S.SUBMITTED,
        },
        {
            "step_no": 2,
            "code": "COMMITTEE_DOCUMENTS",
            "stage_kind": "COMMITTEE",
            "organisation_kind": "COMMITTEE",
            "done_state": S.AWAITING_ISSUE,
        },
        {
            "step_no": 3,
            "code": "ISSUE",
            "stage_kind": "SYSTEM",
            "organisation_kind": "SYSTEM",
            "system_action": "ISSUE_LICENCE",
            "done_state": S.ISSUED,
        },
    ]
    return [{**base, **step, **(number_of or {}).get(str(step["code"]), {})} for step in steps]


def create_chain(actor: Any, app_type: str, steps: list[dict[str, Any]]) -> ApprovalPolicy:
    return approval_policies.create_policy(
        actor=actor,
        data={
            "application_type": app_type,
            "name_bn": "ক",
            "name_en": "A",
            "op_zone": None,
            "is_active": False,
            "steps": steps,
        },
    )


def issues_of(call: Any) -> list[str]:
    with pytest.raises(BusinessRuleError) as err:
        call()
    assert err.value.data is not None
    return [i["code"] for i in err.value.data["issues"]]


@pytest.mark.parametrize(
    "app_type,change,codes",
    [
        ("LICENCE_RENEWAL", {}, ["POLICY_COMMITTEE_TYPE"]),
        ("MODEL_APPROVAL", {"COMMITTEE_DOCUMENTS": {"code": "X"}}, ["POLICY_COMMITTEE_STEP"]),
        ("MODEL_APPROVAL", {"COMMITTEE_DOCUMENTS": {"role": "cro"}}, ["POLICY_COMMITTEE_STEP"]),
        (
            "MODEL_APPROVAL",
            {"SUBMIT": {"organisation_kind": "DSCC", "role": "cro"}},
            ["POLICY_LICENCE_SUBMIT"],
        ),
        ("MODEL_APPROVAL", {"SUBMIT": {"step_no": 2}}, ["POLICY_LICENCE_SUBMIT"]),
        (
            "MODEL_APPROVAL",
            {"ISSUE": {"system_action": ""}},
            ["POLICY_LICENCE_ISSUE", "POLICY_LICENCE_STATE"],
        ),
        ("MODEL_APPROVAL", {"COMMITTEE_DOCUMENTS": {"done_state": ""}}, ["POLICY_LICENCE_ISSUE"]),
        (
            "MODEL_APPROVAL",
            {"COMMITTEE_DOCUMENTS": {"entry_state": S.REGISTERED}},
            ["POLICY_LICENCE_STATE"],
        ),
        ("MANUFACTURER_LICENCE", {}, ["POLICY_LICENCE_FEE"]),  # MFR_LIC is missing
    ],
)
def test_a_licence_chain_the_engine_cannot_run_is_refused(rbac_admin, app_type, change, codes):
    steps = chain(change)
    assert issues_of(lambda: create_chain(rbac_admin, app_type, steps)) == codes


def test_good_licence_chains_are_saved_and_the_seeded_ones_reactivate(rbac_admin):
    policy = create_chain(rbac_admin, "MODEL_APPROVAL", chain())
    assert approval_policies.set_active(actor=rbac_admin, policy=policy, active=True).is_active
    ApprovalPolicy.objects.all().delete()
    call_command("seed_fees", verbosity=0)
    call_command("seed_policies", verbosity=0)
    seeded = list(ApprovalPolicy.objects.filter(application_type__in=LICENCE_TYPES))
    assert len(seeded) == 5
    for row in seeded:
        approval_policies.set_active(actor=rbac_admin, policy=row, active=False)
        assert approval_policies.set_active(actor=rbac_admin, policy=row, active=True).is_active


def test_the_real_submit_path_reaches_the_committee(rbac_admin, trio):
    call_command("seed_fees", verbosity=0)
    setting.change_setting(actor=rbac_admin, key="LICENCE_DOCS_MODEL_APPROVAL", value=[])
    ApprovalPolicy.objects.filter(application_type="MODEL_APPROVAL").update(is_active=False)
    policy = create_chain(rbac_admin, "MODEL_APPROVAL", chain())
    approval_policies.set_active(actor=rbac_admin, policy=policy, active=True)
    person = make_person(rbac_admin, name_bn="নাসিমা বেগম", name_en="NASIMA BEGUM")
    app = licence_apps.create(actor=rbac_admin, type="MODEL_APPROVAL", applicant=person)
    for invoice in app.invoices.filter(status="UNPAID"):
        invoices.mock_pay(actor=rbac_admin, invoice_id=invoice.pk)
    app.refresh_from_db()
    assert app.state == S.FORM_OPEN
    licence_apps.submit(actor=rbac_admin, application=app)
    app.refresh_from_db()
    assert app.state == S.UNDER_COMMITTEE_REVIEW
    assert round_of(app).status == "OPEN" and round_of(app).committee is not None


def test_a_cancelled_round_says_who_closed_the_work(rbac_admin, trio):
    app = submitted(rbac_admin)
    round_ = round_of(app)
    with transaction.atomic():
        locked = Application.objects.select_for_update().get(pk=app.pk)
        engine.cancel_workflow(locked, actor=rbac_admin)
    entry = AuditLog.objects.get(
        entity="licensing.committee_round", entity_id=str(round_.pk), action="UPDATE"
    )
    assert entry.actor_user == rbac_admin


# ------------------------------------------------------------------ the member-secretary


def paper(actor: Any, n: int = 1, purpose: str = "COMMITTEE_FILE") -> File:
    return File.objects.create(
        object_key=f"x34/{n}.pdf",
        original_name=f"paper{n}.pdf",
        mime_type="application/pdf",
        size_bytes=10,
        sha256=f"{n:064d}",
        purpose=purpose,
        uploaded_by=actor,
    )


def test_the_secretary_sets_and_moves_the_factory_visit_with_the_members(rbac_admin, trio):
    _, chair, secretary, member = trio
    app = submitted(rbac_admin)
    round_ = round_of(app)
    day = timezone.localdate() + timedelta(days=3)
    for user in (chair, member):
        assert (
            code_of(lambda user=user: committees.schedule_visit(actor=user, round=round_, day=day))
            == "ROUND_NOT_MEMBER"
        )
    visit = committees.schedule_visit(actor=secretary, round=round_, day=day, location="শ্যামপুর কারখানা")
    assert (visit.purpose, visit.date, visit.location) == (
        "FACTORY_VISIT",
        day,
        "শ্যামপুর কারখানা",
    )
    assert {u.pk for u in visit.officers.all()} == {chair.pk, secretary.pk, member.pk}
    moved = committees.schedule_visit(actor=secretary, round=round_, day=day + timedelta(days=1))
    assert moved.pk == visit.pk and moved.reschedule_count == 1
    assert Appointment.objects.filter(status=AppointmentStatus.SCHEDULED).count() == 1


def test_moving_the_visit_keeps_the_others_and_the_place_and_only_the_latest_round_may(
    rbac_admin, trio, django_user_model, grant
):
    """M4."""
    _, chair, secretary, _ = trio
    app = submitted(rbac_admin, second=True)
    first = round_of(app)
    day = timezone.localdate() + timedelta(days=3)
    visit = committees.schedule_visit(actor=secretary, round=first, day=day, location="শ্যামপুর কারখানা")
    inspector = django_user_model.objects.create_user("insp@dscc.local", "pw", user_type="STAFF")
    grant(inspector, "page.appointments")
    visit.officers.add(inspector)
    moved = committees.schedule_visit(actor=secretary, round=first, day=day + timedelta(days=1))
    assert inspector in moved.officers.all() and moved.location == "শ্যামপুর কারখানা"
    vote_all(first, chair, secretary)
    committees.decide(actor=chair, round=first, decision="APPROVE")
    assert (
        code_of(lambda: committees.schedule_visit(actor=secretary, round=first, day=day))
        == "ROUND_NOT_CURRENT"
    )
    committees.schedule_visit(actor=secretary, round=round_of(app), day=day)


def test_an_upheld_appeal_opens_no_round(rbac_admin, trio):
    _, chair, secretary, member = trio
    app = submitted(rbac_admin)
    first = round_of(app)
    vote_all(first, chair, secretary, member, choice="REJECT", remarks=REFUSAL)
    committees.decide(actor=chair, round=first, decision="REJECT", remarks=REFUSAL)
    appeal = appeals.file_appeal(actor=rbac_admin, application=app, grounds="পুনর্বিবেচনা চাই")
    appeals.decide_appeal(actor=rbac_admin, appeal=appeal, decision="UPHELD", note="বহাল রইল")
    app.refresh_from_db()
    assert app.state == S.REJECTED and app.committee_rounds.count() == 1


def test_papers_and_closing_the_round(
    rbac_admin, trio, monkeypatch, django_capture_on_commit_callbacks
):
    made: list[str] = []
    monkeypatch.setattr(
        "apps.licensing.tasks.make_committee_minutes.delay", lambda pk: made.append(str(pk))
    )
    _, chair, secretary, member = trio
    round_ = round_of(submitted(rbac_admin))
    assert code_of(lambda: committees.close(actor=secretary, round=round_)) == "ROUND_NOT_DECIDED"
    for bad in (paper(member, 1), paper(secretary, 2, "APPLICATION_DOC")):
        assert (
            code_of(
                lambda bad=bad: committees.attach(actor=secretary, round=round_, file_id=bad.pk)
            )
            == "COMMITTEE_FILE_INVALID"
        )
    mine = paper(secretary, 3)
    committees.attach(actor=secretary, round=round_, file_id=mine.pk)
    assert (
        code_of(lambda: committees.attach(actor=member, round=round_, file_id=paper(member, 4).pk))
        == "ROUND_NOT_MEMBER"
    )
    vote_all(round_, chair, secretary)
    committees.decide(actor=chair, round=round_, decision="APPROVE")
    made.clear()
    with django_capture_on_commit_callbacks(execute=True):
        closed = committees.close(actor=secretary, round=round_)
    assert closed.status == "CLOSED" and closed.closed_by == secretary
    assert made == [str(round_.pk)]
    assert committee_documents.context(closed)["attachments"] == ["paper3.pdf"]
    assert (
        code_of(
            lambda: committees.attach(actor=secretary, round=round_, file_id=paper(secretary, 5).pk)
        )
        == "ROUND_CLOSED"
    )
    assert code_of(lambda: committees.close(actor=secretary, round=round_)) == "ROUND_CLOSED"


# ------------------------------------------------------------------ messages, purge


def test_the_sitting_members_are_told_and_the_purge_keeps_the_committee(rbac_admin, trio, settings):
    from apps.core.models import EventLog
    from apps.licensing.models import Committee, CommitteeMembership
    from apps.notify import catalogue

    _, chair, secretary, member = trio
    round_ = round_of(submitted(rbac_admin))
    assert EventLog.objects.filter(code="committee.round_opened").exists()
    context = catalogue._committee_context({"round": str(round_.pk)})
    assert context is not None and context.applicant is None
    # M3: the link opens the officer portal, where the committee works
    assert context.officer_path == f"/officer/committee/rounds/{round_.pk}"
    assert set(context.values["member_ids"]) == {str(u.pk) for u in (chair, secretary, member)}
    vote_all(round_, chair, secretary)
    committees.decide(actor=chair, round=round_, decision="APPROVE")
    assert EventLog.objects.filter(code="committee.decided").exists()

    settings.DEBUG = True
    settings.ALLOW_PURGE = True
    call_command("purge_demo_data", yes=True, verbosity=0)
    assert not CommitteeRound.objects.exists() and not CommitteeVote.objects.exists()
    assert Committee.objects.count() == 1 and CommitteeMembership.objects.count() == 3


# ------------------------------------------------------------------ audit Phase X3


def test_a_member_seated_while_a_round_is_open_is_told(rbac_admin, person_of):
    from apps.core.models import EventLog
    from apps.notify import catalogue

    round_ = round_of(submitted(rbac_admin))  # no committee yet: it waits
    committee = committees.save_committee(
        actor=rbac_admin, name_bn="মডেল কমিটি", name_en="Model Committee", purpose="MODEL"
    )
    chair = person_of("late-chair", "committee_chair")
    before = EventLog.objects.filter(code="committee.round_opened").count()
    committees.add_member(actor=rbac_admin, committee=committee, user_id=chair.pk, role="CHAIR")
    assert EventLog.objects.filter(code="committee.round_opened").count() == before + 1
    context = catalogue._committee_context({"round": str(round_.pk), "members": [str(chair.pk)]})
    assert context is not None and context.values["member_ids"] == [str(chair.pk)]


def test_a_committee_right_is_not_one_an_administrator_can_hand_on(person_of):
    from apps.iam.selectors import effective_access
    from apps.iam.services import _common

    member = person_of("seat-only", "committee_member")
    access = effective_access(member)
    assert access.has("committee.vote") and not access.scopes_for("committee.vote")
    with pytest.raises(BusinessRuleError) as exc:
        _common.assert_permission_ceiling(member, ["committee.vote"])
    assert exc.value.code == "PERMISSION_CEILING"
