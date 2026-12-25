import itertools
from datetime import date, timedelta

import pytest
import time_machine
from django.core.management import call_command
from django.utils import timezone

from apps.compliance.tests.helpers import all_parts_match
from apps.core import calendar
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import EventLog
from apps.core.settings_services import change_setting
from apps.fleet.tests.factories import make_zone
from apps.iam import access
from apps.iam.enums import ScopeType
from apps.iam.models import Role, UserRole
from apps.iam.testing import user_kwargs_for_role
from apps.workflow import approvals, engine, services
from apps.workflow.models import (
    ApplicationDocument,
    ApprovalPolicy,
    ApprovalStep,
    ApprovalTask,
    Clarification,
    Escalation,
)
from apps.workflow.tests.factories import World, approve_garage

pytestmark = pytest.mark.django_db
_n = itertools.count(1)


@pytest.fixture(autouse=True)
def masters(db):
    call_command("seed_permissions", verbosity=0)
    call_command("seed_roles", verbosity=0)
    call_command("seed_policies", verbosity=0)


@pytest.fixture
def world(django_user_model):
    admin = django_user_model.objects.create_user(
        "adm@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    return World(admin)


@pytest.fixture
def person(django_user_model, world):
    """``person("officer")``: a staff user holding that role in the world's zone."""

    def make(role_code, *, zone=None, scope=ScopeType.OP_ZONE):
        n = next(_n)
        user = django_user_model.objects.create_user(
            f"{role_code}{n}@dscc.local",
            "pw-12345-test",
            user_type="STAFF",
            full_name_en=f"{role_code} {n}",
            **user_kwargs_for_role(role_code),
        )
        z = zone or world.zone
        UserRole.objects.create(
            user=user,
            role=Role.objects.get(code=role_code),
            scope_type=scope,
            scope_ids=[z.pk] if scope == ScopeType.OP_ZONE else [],
        )
        access.bump_user_version(user.pk)
        return user

    return make


@pytest.fixture
def senior_role(db):
    """A role ranked above `approver` with the same permissions (as the dev `approver.senior`)."""
    approver = Role.objects.get(code="cro")
    role = Role.objects.create(
        code="approver_higher_rank", name_bn="জ্যেষ্ঠ", name_en="Senior", rank=60
    )
    for rp in approver.role_permissions.all():
        role.role_permissions.create(permission=rp.permission)
    return role


def submitted(world, type="NEW"):
    app = world.fill(world.draft(type))
    return approve_garage(services.submit_application(actor=world.actor, application=app))


def verify_docs(app):
    ApplicationDocument.objects.filter(application=app, file__isnull=False).update(
        status="VERIFIED"
    )


def pass_fitness(app, inspector, traffic=None, *, horn=38, speed=24):
    """The inspector records a passing inspection linked to ``app``; with ``traffic`` the Traffic
    Division countersigns the certificate too. Returns the certificate."""
    from apps.compliance import services as fitness

    call_command("seed_checklist", verbosity=0)
    call_command("seed_inspection_centres", verbosity=0)
    insp = fitness.start_inspection(actor=inspector, vehicle=app.vehicle, application_id=app.pk)
    # the fitness fee is paid before the inspection can be completed (P4.1); in the W5.1 flow the
    # payment stage has already paid it
    if insp.invoice is not None and insp.invoice.status != "PAID":
        from apps.finance import invoices

        invoices.mock_pay(actor=inspector, invoice_id=insp.invoice_id)
    values = {"HORN": horn, "SPEED_CONTROLLER": speed}
    fitness.record_results(
        actor=inspector,
        inspection=insp,
        results=[
            {"item": i.code, "passed": True, "measured_value": values.get(i.code)}
            for i in insp.checklist.items.all()
        ],
    )
    fitness.record_verification(
        actor=inspector,
        inspection=insp,
        verification={"documents": True, "nid": True, "chassis": True},
        serial_matches=all_parts_match(insp),
    )  # an application's inspection passes only with the ticks (W6.2) and the parts (X5.4)
    insp = fitness.complete_inspection(actor=inspector, inspection=insp)
    cert = insp.certificate
    if traffic is not None:
        cert = fitness.countersign_certificate(actor=traffic, certificate=cert)
    return cert


def open_task(app, role_code=None):
    qs = ApprovalTask.objects.filter(application=app, status="PENDING").select_related("step__role")
    if role_code:
        qs = qs.filter(step__role__code=role_code)
    return qs.first()


def policy_for(type="NEW"):
    return ApprovalPolicy.objects.get(application_type=type, op_zone__isnull=True, is_active=True)


def custom_policy(type, steps, zone=None):
    """Replace the all-zones policy of ``type``; steps: (no, role, mode, n, sla, gates, reject)."""
    ApprovalPolicy.objects.filter(application_type=type, op_zone=zone, is_active=True).update(
        is_active=False
    )
    p = ApprovalPolicy.objects.create(
        application_type=type, op_zone=zone, name_bn="ক", name_en="custom", version=2
    )
    for no, role, mode, n, days, gate_list, allow in steps:
        ApprovalStep.objects.create(
            policy=p, step_no=no, name_bn=f"ধাপ {no}", name_en=f"Step {no}",
            role=Role.objects.get(code=role),
            mode=mode, min_approvals=n, sla_working_days=days, gates=gate_list, allow_reject=allow,
        )  # fmt: skip
    return p


LEGACY_STEPS = [
    (1, "officer", "ANY_ONE", 1, 5, ["DOCS_VERIFIED"], False),
    (2, "police_inspector", "ANY_ONE", 1, 10, ["INSPECTION_PASSED"], False),
    (3, "police_countersigner", "ANY_ONE", 1, 7, ["FITNESS_COUNTERSIGNED"], False),
    (
        4,
        "cro",
        "ANY_ONE",
        1,
        5,
        ["DOCS_VERIFIED", "FEE_PAID", "NID_LIMIT_OK", "QUOTA_AVAILABLE"],
        False,
    ),
]


@pytest.fixture
def legacy_chain(masters):
    """The four officer steps NEW had before W5.1, as an explicit policy: the engine mechanics
    (claim, reassign, return, SLA) are tested on officer tasks; the W5.1 stage chain itself is
    tested in test_lifecycle.py."""
    return custom_policy("NEW", LEGACY_STEPS)


# ------------------------------------------------------------------ an officer chain


def test_a_four_step_officer_chain_runs_and_ends_registered(
    world, person, django_capture_on_commit_callbacks, legacy_chain
):
    r, i, t, a = (
        person("officer"),
        person("police_inspector"),
        person("police_countersigner"),
        person("cro"),
    )
    with django_capture_on_commit_callbacks(execute=True):
        app = submitted(world)
    assert app.state == "UNDER_DSCC_VERIFICATION" and app.policy_id == policy_for().pk
    steps = list(app.workflow_steps.order_by("step_no"))
    assert [s.role.code for s in steps] == [
        "officer",
        "police_inspector",
        "police_countersigner",
        "cro",
    ]
    assert [s.status for s in steps] == ["ACTIVE", "PENDING", "PENDING", "PENDING"] and steps[
        -1
    ].is_final
    assert [x.step.role.code for x in ApprovalTask.objects.filter(application=app)] == ["officer"]

    # the first step needs the documents verified (gate); the refused attempt changes nothing
    with pytest.raises(BusinessRuleError) as e:
        approvals.approve(actor=r, task=open_task(app))
    assert e.value.code == "GATE_FAILED" and e.value.data["gates"] == ["DOCS_VERIFIED"]
    assert e.value.message_bn and e.value.message_en
    app.refresh_from_db()
    assert app.state == "UNDER_DSCC_VERIFICATION"

    verify_docs(app)
    approvals.claim(actor=r, task=open_task(app))
    app.refresh_from_db()
    assert app.state == "UNDER_DSCC_VERIFICATION"  # the first officer action
    with django_capture_on_commit_callbacks(execute=True):
        approvals.approve(actor=r, task=open_task(app, "officer"), comment="ok")
        with pytest.raises(BusinessRuleError) as no_inspection:  # the Inspector step needs a PASS
            approvals.approve(actor=i, task=open_task(app, "police_inspector"))
        assert no_inspection.value.data["gates"] == ["INSPECTION_PASSED"]
        cert = pass_fitness(app, i)
        approvals.approve(actor=i, task=open_task(app, "police_inspector"))
        with pytest.raises(BusinessRuleError) as no_countersign:  # Traffic needs the countersign
            approvals.approve(actor=t, task=open_task(app, "police_countersigner"))
        assert no_countersign.value.data["gates"] == ["FITNESS_COUNTERSIGNED"]
        from apps.compliance import services as fitness

        fitness.countersign_certificate(actor=t, certificate=cert)
        approvals.approve(actor=t, task=open_task(app, "police_countersigner"))
        approvals.approve(actor=a, task=open_task(app, "cro"))
    app.refresh_from_db()
    assert app.state == "REGISTERED" and app.decision == "APPROVED" and app.decided_at is not None
    assert all(s.status == "DONE" for s in app.workflow_steps.all())
    codes = list(EventLog.objects.order_by("id").values_list("code", flat=True))
    assert codes.count("application.approved") == 1 and codes.count("task.approved") == 4
    assert codes[0] == "task.assigned" or "application.submitted" in codes
    assert [e for e in app.events.values_list("event", flat=True)].count("STEP_APPROVED") == 4


def test_the_final_step_also_refuses_while_the_application_invoice_is_unpaid(world, person):
    from django.core.management import call_command

    from apps.finance import invoices
    from apps.workflow import billing

    custom_policy("NEW", [(1, "cro", "ANY_ONE", 1, 5, ["FEE_PAID"], False)])
    a = person("cro")
    app = submitted(world)
    call_command("seed_fees", verbosity=0)
    invoice = billing.ensure_application_invoice(actor=a, app=app, payer=app.applicant_person)
    assert invoice is not None and invoice.total == 100  # the VAT-free form fee (W3.1, W5.2)
    with pytest.raises(BusinessRuleError) as e:
        approvals.approve(actor=a, task=open_task(app))
    assert e.value.code == "GATE_FAILED" and e.value.data["gates"] == ["FEE_PAID"]
    invoices.mock_pay(actor=a, invoice_id=invoice.pk)
    approvals.approve(actor=a, task=open_task(app))
    app.refresh_from_db()
    assert app.state == "REGISTERED"


def test_nothing_due_when_no_fee_was_active_counts_as_paid(world, person):
    from apps.workflow import billing

    app = submitted(world)  # fees not seeded: nothing was billed
    assert billing.application_invoice(app) is None and billing.fee_cleared(app)


def test_no_policy_leaves_the_application_with_dscc_verification(world):
    ApprovalPolicy.objects.filter(application_type="NEW").update(is_active=False)
    app = submitted(world)
    # an officer handles it by hand (W5.1: DSCC verification)
    assert app.state == "UNDER_DSCC_VERIFICATION"
    assert not app.workflow_steps.exists() and app.policy_id is None


# ------------------------------------------------------------------ parallel steps and modes


def test_parallel_steps_advance_only_after_both_are_done(world, person):
    custom_policy(
        "NEW",
        [
            (1, "police_inspector", "ANY_ONE", 1, 5, [], False),
            (1, "police_countersigner", "ANY_ONE", 1, 5, [], False),
            (2, "cro", "ANY_ONE", 1, 5, [], False),
        ],
    )
    i, t, a = person("police_inspector"), person("police_countersigner"), person("cro")
    app = submitted(world)
    assert sorted(x.step.role.code for x in ApprovalTask.objects.filter(application=app)) == [
        "police_countersigner",
        "police_inspector",
    ]
    approvals.approve(actor=i, task=open_task(app, "police_inspector"))
    assert not ApprovalTask.objects.filter(
        application=app, step__role__code="cro"
    ).exists()  # one is not enough
    approvals.approve(actor=t, task=open_task(app, "police_countersigner"))
    assert open_task(app, "cro") is not None
    approvals.approve(actor=a, task=open_task(app, "cro"))
    app.refresh_from_db()
    assert app.state == "REGISTERED"


def test_an_admin_or_super_admin_acts_on_any_task_even_one_named_for_someone_else(world, person):
    from apps.workflow import approval_selectors

    custom_policy("NEW", [(1, "cro", "ALL", 1, 5, [], False)])
    named, _second = person("cro"), person("cro")
    admin = person("dscc_admin", scope=ScopeType.ALL)
    outsider = person("cro", zone=make_zone("Z8", "খ", "KHA"))
    app = submitted(world)
    task = ApprovalTask.objects.filter(application=app, assignee_user=named).get()
    assert engine.can_act(admin, task) and not engine.can_act(outsider, task)
    assert task in approval_selectors.visible_tasks(admin, "unclaimed")
    approvals.approve(actor=admin, task=task)  # no TASK_NOT_ELIGIBLE
    task.refresh_from_db()
    assert task.status != "OPEN" and task.decided_by_id == admin.pk
    super_admin = person("super_admin", scope=ScopeType.ALL)
    other = ApprovalTask.objects.filter(application=app).exclude(pk=task.pk).first()
    assert other is not None and engine.can_act(super_admin, other)


def test_all_mode_needs_every_eligible_person_snapshotted_at_opening(world, person):
    custom_policy("NEW", [(1, "cro", "ALL", 1, 5, [], False)])
    a1, a2 = person("cro"), person("cro")
    app = submitted(world)
    tasks = ApprovalTask.objects.filter(application=app)
    assert {x.assignee_user_id for x in tasks} == {a1.pk, a2.pk}
    late = person("cro")  # joins after the step opened: not part of the snapshot
    with pytest.raises(BusinessRuleError) as e:
        approvals.approve(actor=late, task=tasks.first())
    assert e.value.code == "TASK_NOT_ELIGIBLE"
    approvals.approve(actor=a1, task=tasks.get(assignee_user=a1))
    app.refresh_from_db()
    assert app.state != "APPROVED" and app.workflow_steps.get().status == "ACTIVE"
    approvals.approve(actor=a2, task=tasks.get(assignee_user=a2))
    app.refresh_from_db()
    assert app.state == "REGISTERED"


def test_min_n_needs_n_different_people(world, person):
    custom_policy("NEW", [(1, "cro", "MIN_N", 2, 5, [], False)])
    a1, a2 = person("cro"), person("cro")
    app = submitted(world)
    assert ApprovalTask.objects.filter(application=app, status="PENDING").count() == 2
    approvals.approve(
        actor=a1, task=ApprovalTask.objects.filter(application=app, status="PENDING").first()
    )
    with pytest.raises(BusinessRuleError) as e:
        approvals.approve(actor=a1, task=open_task(app))
    assert e.value.code == "STEP_ALREADY_APPROVED_BY_YOU"
    approvals.approve(actor=a2, task=open_task(app))
    app.refresh_from_db()
    assert app.state == "REGISTERED"


def test_any_one_is_finished_by_the_first_approval(world, person):
    custom_policy("NEW", [(1, "cro", "ANY_ONE", 1, 5, [], False)])
    a1, a2 = person("cro"), person("cro")
    app = submitted(world)
    approvals.approve(actor=a2, task=open_task(app))
    app.refresh_from_db()
    assert app.state == "REGISTERED"
    with pytest.raises(BusinessRuleError):
        approvals.approve(
            actor=a1, task=ApprovalTask.objects.get(application=app)
        )  # already decided


# ------------------------------------------------------------------ eligibility and scope


def test_only_holders_of_the_role_in_the_zone_with_the_permission_may_act(
    world, person, django_user_model, legacy_chain
):
    r = person("officer")
    elsewhere = person("officer", zone=make_zone("Z1", "ক", "KA"))
    wrong_role = person("police_inspector")
    nobody = django_user_model.objects.create_user(
        "n@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    app = submitted(world)
    verify_docs(app)
    task = open_task(app)
    for user in (elsewhere, wrong_role, nobody):
        with pytest.raises(BusinessRuleError) as e:
            approvals.claim(actor=user, task=task)
        assert e.value.code == "TASK_NOT_ELIGIBLE"
    assert [u.pk for u in engine.eligible_users(task.step.role, world.zone)] == [r.pk]
    everywhere = person("officer", scope=ScopeType.ALL)
    assert {u.pk for u in engine.eligible_users(task.step.role, world.zone)} == {
        r.pk,
        everywhere.pk,
    }


# ------------------------------------------------------------------ reject / return / resubmit


def test_the_shortest_rejection_reason_is_a_setting(world, person, legacy_chain, admin_user):
    """X11 I-10: REJECT_REASON_MIN_CHARS decides, not a number in the code."""
    officer = person("officer")
    task = open_task(submitted(world))

    def code_for(length: int) -> str:
        with pytest.raises(BusinessRuleError) as e:
            approvals.reject(
                actor=officer, task=task, reason_bn="ক" * length, reason_en="x" * length
            )
        return e.value.code

    # the length is checked first; a reason that is long enough meets the next rule (this step)
    assert (code_for(19), code_for(20)) == ("REJECT_REASON_REQUIRED", "REJECT_NOT_ALLOWED")
    change_setting(actor=admin_user, key="REJECT_REASON_MIN_CHARS", value=30)
    assert (code_for(29), code_for(30)) == ("REJECT_REASON_REQUIRED", "REJECT_NOT_ALLOWED")
    change_setting(actor=admin_user, key="REJECT_REASON_MIN_CHARS", value=5)
    assert (code_for(4), code_for(5)) == ("REJECT_REASON_REQUIRED", "REJECT_NOT_ALLOWED")


def test_reject_is_only_for_the_final_step_unless_the_step_allows_it(world, person, legacy_chain):
    r, a = person("officer"), person("cro")
    app = submitted(world)
    reason = "x" * 25
    with pytest.raises(BusinessRuleError) as e:
        approvals.reject(actor=r, task=open_task(app), reason_bn=reason, reason_en=reason)
    assert e.value.code == "REJECT_NOT_ALLOWED"
    # a short reason is refused first, in both languages
    with pytest.raises(BusinessRuleError) as e:
        approvals.reject(actor=r, task=open_task(app), reason_bn="ছোট", reason_en=reason)
    assert e.value.code == "REJECT_REASON_REQUIRED"
    custom_policy(
        "NEW",
        [
            (1, "officer", "ANY_ONE", 1, 5, [], True),
            (2, "cro", "ANY_ONE", 1, 5, [], False),
        ],
    )
    app2 = submitted(world)
    out = approvals.reject(
        actor=r,
        task=open_task(app2),
        reason_bn="নথি অসম্পূর্ণ বলে প্রত্যাখ্যাত",
        reason_en="Rejected: documents incomplete",
    )
    assert (
        out.state == "REJECTED"
        and out.decision == "REJECTED"
        and "incomplete" in out.decision_reason_en
    )
    assert not ApprovalTask.objects.filter(application=app2, status="PENDING").exists()
    assert not app2.workflow_steps.filter(status__in=["ACTIVE", "PENDING"]).exists()
    assert "application.rejected" in EventLog.objects.values_list("code", flat=True)
    assert a  # the approver exists but was never reached


def test_return_then_resubmit_restarts_at_the_returning_step(world, person, legacy_chain):
    r, i = person("officer"), person("police_inspector")
    app = submitted(world)
    verify_docs(app)
    approvals.approve(actor=r, task=open_task(app))
    task = open_task(app, "police_inspector")
    with pytest.raises(BusinessRuleError):
        approvals.return_for_correction(actor=i, task=task, reason=" ")
    out = approvals.return_for_correction(actor=i, task=task, reason="Photos are blurred")
    assert out.state == "RETURNED" and out.restart_step_no == 2
    assert not ApprovalTask.objects.filter(application=app, status="PENDING").exists()
    # the applicant adds a document and a note, then resubmits
    from apps.workflow.tests.factories import app_file

    approvals.add_document(
        actor=world.actor,
        application=app,
        doc_type="PHOTO",
        file_id=app_file(mime="image/png").pk,  # a photo must be a picture (W5 audit)
    )
    again = approvals.resubmit(actor=world.actor, application=app, note="new photos")
    assert again.state == "UNDER_DSCC_VERIFICATION"
    steps = {s.step_no: s.status for s in again.workflow_steps.all()}
    assert steps == {1: "DONE", 2: "ACTIVE", 3: "PENDING", 4: "PENDING"}  # step 1 is not repeated
    assert open_task(app, "police_inspector") is not None and not open_task(app, "officer")
    with pytest.raises(BusinessRuleError) as e:
        approvals.resubmit(actor=world.actor, application=app)  # not returned any more
    assert e.value.code == "APPLICATION_NOT_RETURNED"
    with pytest.raises(BusinessRuleError):
        approvals.add_document(
            actor=world.actor,
            application=app,
            doc_type="PHOTO",
            file_id=app_file(mime="image/png").pk,
        )


# ------------------------------------------------------------------ clarification and the SLA clock


def test_a_clarification_pauses_the_task_clock_and_the_answer_pushes_the_due_date(
    world, person, legacy_chain
):
    r = person("officer")
    with time_machine.travel("2026-12-01 10:00 +06:00", tick=False):  # a Tuesday
        app = submitted(world)
        task = open_task(app)
        due = task.due_on
        assert due == calendar.add_working_days(date(2026, 12, 1), 5)
        item = approvals.request_clarification(actor=r, task=task, question="Which garage?")
        with pytest.raises(BusinessRuleError) as e:
            approvals.request_clarification(actor=r, task=task, question="again")
        assert e.value.code == "CLARIFICATION_OPEN"
        task.refresh_from_db()
        assert task.paused_at is not None
    with time_machine.travel("2026-12-08 10:00 +06:00", tick=False):  # a week later
        waited = calendar.working_days_between(date(2026, 12, 1), date(2026, 12, 8))
        assert engine.refresh_sla(date(2026, 12, 8)) == {
            "amber": 0,
            "red": 0,
        }  # paused: no transitions
        approvals.answer_clarification(
            actor=world.actor, clarification=item, answer="The Z9 garage"
        )
        task.refresh_from_db()
        assert task.paused_at is None and task.paused_days == waited
        assert task.due_on == calendar.add_working_days(due, waited)
        with pytest.raises(BusinessRuleError) as e:
            approvals.answer_clarification(actor=world.actor, clarification=item, answer="twice")
        assert e.value.code == "CLARIFICATION_NOT_FOUND"
    assert Clarification.objects.get().answer == "The Z9 garage"


# ------------------------------------------------------------------ claim lock


def test_claiming_locks_the_task_for_two_hours(world, person, legacy_chain):
    r1, r2 = person("officer"), person("officer")
    app = submitted(world)
    task = open_task(app)
    with time_machine.travel("2026-12-01 10:00 +06:00", tick=False):
        approvals.claim(actor=r1, task=task)
        with pytest.raises(ConflictError) as e:
            approvals.claim(actor=r2, task=task)
        assert e.value.status_code == 409 and e.value.code == "TASK_CLAIMED_BY_OTHER"
        verify_docs(app)
        with pytest.raises(ConflictError):
            approvals.approve(actor=r2, task=task)  # cannot act on a task someone else holds
    with time_machine.travel("2026-12-01 12:05 +06:00", tick=False):  # the lock has expired
        approvals.claim(actor=r2, task=task)
    task.refresh_from_db()
    assert task.claimed_by_id == r2.pk
    approvals.release(actor=r2, task=task)
    task.refresh_from_db()
    assert task.claimed_by_id is None


# ------------------------------------------------------------------ escalation and reassignment


def test_escalation_lists_only_higher_ranked_people_covering_the_zone(world, person, senior_role):
    a = person("cro")
    senior = person("approver_higher_rank", scope=ScopeType.ALL)
    other_zone_senior = person("approver_higher_rank", zone=make_zone("Z1", "ক", "KA"))
    peer = person("cro")
    custom_policy("NEW", [(1, "cro", "ANY_ONE", 1, 5, [], False)])
    app = submitted(world)
    task = open_task(app)
    targets = approvals.escalation_targets(a, task)
    assert {t["user_id"] for t in targets} >= {str(senior.pk)}
    assert str(peer.pk) not in {t["user_id"] for t in targets}  # same rank
    assert str(other_zone_senior.pk) not in {t["user_id"] for t in targets}  # wrong zone
    assert str(a.pk) not in {t["user_id"] for t in targets}
    assert all(t["rank"] > 50 for t in targets)
    with pytest.raises(BusinessRuleError) as e:
        approvals.escalate(actor=a, task=task, to_user=peer, reason="please")
    assert e.value.code == "ESCALATE_TARGET_INVALID"


def test_an_escalated_task_moves_and_both_people_see_it_in_the_history(world, person, senior_role):
    a = person("cro")
    senior = person("approver_higher_rank")
    custom_policy("NEW", [(1, "cro", "ANY_ONE", 1, 5, [], False)])
    app = submitted(world)
    old = open_task(app)
    new = approvals.escalate(actor=a, task=old, to_user=senior, reason="Needs a senior decision")
    old.refresh_from_db()
    assert (
        old.status == "ESCALATED" and new.assignee_user_id == senior.pk and new.due_on == old.due_on
    )
    row = Escalation.objects.get()
    assert (row.from_user_id, row.to_user_id, row.task_id) == (a.pk, senior.pk, old.pk)
    assert "ESCALATED" in app.events.values_list("event", flat=True)
    with pytest.raises(BusinessRuleError):
        approvals.approve(actor=a, task=new)  # no longer theirs
    approvals.approve(actor=senior, task=new)
    app.refresh_from_db()
    assert app.state == "REGISTERED"


def test_reassign_needs_the_permission_and_a_holder_of_the_role(world, person, legacy_chain):
    r1, r2 = person("officer"), person("officer")
    manager = person(
        "super_admin", scope=ScopeType.ALL
    )  # no other seeded role holds approval.reassign
    app = submitted(world)
    task = open_task(app)
    with pytest.raises(BusinessRuleError) as e:
        approvals.reassign(actor=r1, task=task, to_user=r2)  # a reviewer has no approval.reassign
    assert e.value.code == "TASK_NOT_ELIGIBLE"
    outsider = person("police_inspector")
    with pytest.raises(BusinessRuleError) as e:
        approvals.reassign(actor=manager, task=task, to_user=outsider)
    assert e.value.code == "REASSIGN_TARGET_INVALID"
    approvals.reassign(actor=manager, task=task, to_user=r2)
    task.refresh_from_db()
    assert (
        task.assignee_user_id == r2.pk and engine.can_act(r2, task) and not engine.can_act(r1, task)
    )


# ------------------------------------------------------------------ snapshot, withdraw, SLA


def test_editing_a_policy_does_not_change_an_application_in_flight(world, person, legacy_chain):
    person("officer")
    app = submitted(world)
    before = [
        (s.step_no, s.role.code, s.sla_working_days, tuple(s.gates))
        for s in app.workflow_steps.order_by("step_no")
    ]
    policy = policy_for()
    ApprovalStep.objects.filter(policy=policy).update(sla_working_days=99, gates=[])
    policy.steps.first().delete()
    after = [
        (s.step_no, s.role.code, s.sla_working_days, tuple(s.gates))
        for s in app.workflow_steps.order_by("step_no")
    ]
    assert before == after


def test_withdrawing_cancels_the_open_tasks(world, person, legacy_chain):
    person("officer")
    app = submitted(world)
    services.withdraw_draft(
        actor=world.actor, application=app, reason="changed my mind",
        allowed=("DRAFT", "UNDER_DSCC_VERIFICATION"),
    )  # fmt: skip
    assert not ApprovalTask.objects.filter(application=app, status="PENDING").exists()
    assert ApprovalTask.objects.filter(application=app, status="CANCELLED").count() == 1


def test_sla_goes_amber_then_red_with_one_event_per_transition(world, person, legacy_chain):
    person("officer")
    with time_machine.travel("2026-12-01 10:00 +06:00", tick=False):
        app = submitted(world)
        task = open_task(app)
        assert task.sla_state == "GREEN" and task.due_on == calendar.add_working_days(
            date(2026, 12, 1), 5
        )
    due = task.due_on
    amber_day = calendar.add_working_days(due, 0) - timedelta(days=0)
    # two working days before the due date the task turns amber
    day = date(2026, 12, 1)
    while calendar.working_days_between(day, due) > 2:
        day += timedelta(days=1)
    assert engine.refresh_sla(day) == {"amber": 1, "red": 0}
    assert engine.refresh_sla(day) == {"amber": 0, "red": 0}  # nothing changes: no second event
    task.refresh_from_db()
    assert task.sla_state == "AMBER"
    late = due + timedelta(days=1)
    assert engine.refresh_sla(late) == {"amber": 0, "red": 1}
    assert engine.refresh_sla(late + timedelta(days=3)) == {"amber": 0, "red": 0}
    task.refresh_from_db()
    assert task.sla_state == "RED"
    codes = list(
        EventLog.objects.filter(code__in=["task.sla_amber", "task.sla_breached"]).values_list(
            "code", flat=True
        )
    )
    assert sorted(codes) == ["task.sla_amber", "task.sla_breached"]
    assert amber_day


def test_a_jump_straight_to_overdue_emits_only_the_breach(world, person, legacy_chain):
    person("officer")
    app = submitted(world)
    task = open_task(app)
    engine.refresh_sla(task.due_on + timedelta(days=5))
    codes = list(
        EventLog.objects.filter(code__startswith="task.sla").values_list("code", flat=True)
    )
    assert codes == ["task.sla_breached"]


def test_sla_states_by_the_rule_of_two_days_or_twenty_percent():
    from apps.workflow import sla as s

    start = date(2026, 12, 1)
    due = calendar.add_working_days(start, 10)
    assert s.state_for(start, 10, start) in ("GREEN", "AMBER")
    assert s.state_for(due, 10, start) == "GREEN"
    assert (
        s.state_for(due, 10, calendar.add_working_days(start, 8)) == "AMBER"
    )  # 2 working days left
    assert s.state_for(due, 10, due) == "AMBER"
    assert s.state_for(due, 10, due + timedelta(days=1)) == "RED"
    assert s.state_for(None, 5, start) == "GREEN"
    # a long step: 20 % of 30 working days = 6 days left turns it amber
    long_due = calendar.add_working_days(start, 30)
    assert s.state_for(long_due, 30, calendar.add_working_days(start, 24)) == "AMBER"
    assert s.state_for(long_due, 30, calendar.add_working_days(start, 23)) == "GREEN"


# ------------------------------------------------------------------ policy validation


def test_the_policy_validator_names_each_problem(person):
    person("officer")
    assert [i["code"] for i in engine.validate_policy_steps([])] == ["POLICY_STEPS_EMPTY"]
    bad = [
        {
            "step_no": 0,
            "role": "nobody",
            "mode": "SOMETIMES",
            "sla_working_days": 0,
            "gates": ["NO_SUCH_GATE"],
        },
        {
            "step_no": 1,
            "role": "officer",
            "mode": "MIN_N",
            "min_approvals": 5,
            "sla_working_days": 3,
            "gates": [],
        },
    ]
    codes = [i["code"] for i in engine.validate_policy_steps(bad)]
    assert codes == [
        "POLICY_ROLE_UNKNOWN",
        "POLICY_STEP_NO_INVALID",
        "POLICY_MODE_INVALID",
        "POLICY_SLA_INVALID",
        "POLICY_GATE_UNKNOWN",
        "POLICY_MIN_N_INVALID",
    ]
    good = [
        {
            "step_no": 1,
            "role": "officer",
            "mode": "ANY_ONE",
            "min_approvals": 1,
            "sla_working_days": 3,
            "gates": ["DOCS_VERIFIED"],
        }
    ]
    assert engine.validate_policy_steps(good) == []


def test_the_default_policies_are_seeded_once():
    types = set(
        ApprovalPolicy.objects.filter(is_active=True).values_list("application_type", flat=True)
    )
    assert {
        "NEW",
        "REGULARISE",
        "TRANSFER",
        "DUPLICATE_PLATE",
        "DUPLICATE_BLUE_BOOK",
        "CANCEL",
    } <= types
    # X6.3 (ADR-X54): the retired driver card gets **no** policy — the seed skips it, so no new
    # work can start on it. A policy left over from before the retirement is closed, not deleted,
    # so the applications already on the way keep their steps.
    assert "DRIVER_CARD" not in types
    assert not ApprovalPolicy.objects.filter(
        application_type="DRIVER_CARD", is_active=True
    ).exists()
    call_command("seed_policies", verbosity=0)
    assert ApprovalPolicy.objects.filter(application_type="NEW", is_active=True).count() == 1
    new = policy_for()
    # W5.1: the NEW_REGISTRATION chain of REVISION_W §2
    assert [
        (s.step_no, s.code, s.stage_kind, s.role.code if s.role else "", list(s.gates))
        for s in new.steps.all()
    ] == [
        (1, "FORM_FEE", "PAYMENT", "", []),
        (2, "SUBMIT", "TASK", "", []),
        (3, "FITNESS_FEE", "PAYMENT", "", []),
        (4, "BOOKING", "BOOKING", "", []),
        (5, "INSPECTION", "TASK", "police_inspector", ["INSPECTION_PASSED"]),
        (6, "COUNTERSIGN", "TASK", "police_countersigner", ["FITNESS_COUNTERSIGNED"]),
        (7, "FITNESS_DOCS", "SYSTEM", "", []),
        (8, "REG_FEE", "PAYMENT", "", []),
        (9, "VERIFICATION", "TASK", "officer", ["DOCS_VERIFIED"]),
        (10, "FINAL_APPROVAL", "TASK", "cro", ["FEE_PAID", "NID_LIMIT_OK", "QUOTA_AVAILABLE"]),
        (11, "ISSUANCE", "SYSTEM", "", []),
        (12, "COLLECTION", "TASK", "collection_desk", ["HANDED_OVER"]),  # W7.2: only the OTP
    ]
    steps = {s.code: s for s in new.steps.all()}
    assert steps["VERIFICATION"].auto_skip_rule == "STRAIGHT_THROUGH_TO_CRO"
    assert steps["INSPECTION"].reject_state == "FITNESS_FAILED"
    assert steps["FINAL_APPROVAL"].done_state == "REGISTERED"
    assert steps["REG_FEE"].fee_code == "REG_BY_SEATS"
    assert timezone.now()  # keeps the import used


# ------------------------------------------------------------------ concurrency


@pytest.mark.django_db(transaction=True)
def test_two_officers_approving_the_same_task_at_once_only_one_wins(world, person):
    from concurrent.futures import ThreadPoolExecutor

    from django.db import connections

    custom_policy("NEW", [(1, "cro", "ANY_ONE", 1, 5, [], False)])
    a1, a2 = person("cro"), person("cro")
    app = submitted(world)
    task_id = open_task(app).pk

    def go(user):
        try:
            approvals.approve(actor=user, task=ApprovalTask.objects.get(pk=task_id))
            return "won"
        except BusinessRuleError as exc:
            return exc.code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = sorted(pool.map(go, [a1, a2]))
    assert results == ["TASK_NOT_OPEN", "won"]
    task = ApprovalTask.objects.get(pk=task_id)
    assert task.status == "APPROVED"
    assert ApprovalTask.objects.filter(application=app, status="APPROVED").count() == 1
    app.refresh_from_db()
    assert app.state == "REGISTERED"
    assert EventLog.objects.filter(code="application.approved").count() == 1
