"""X5.2: the factory visit and model test, the post-visit decision with its quota, the licence
fee, and the issue: company, two licences, approved model and the company's login."""

from datetime import timedelta
from typing import Any

import pytest
import time_machine
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import events
from apps.core import settings_services as setting
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.finance import invoices, payments
from apps.finance.models import Payment
from apps.fleet import manufacturers, submissions
from apps.fleet.models import ApprovedModel, Manufacturer
from apps.fleet.tests.chassis_helpers import components
from apps.iam.exceptions import ServiceUnavailable
from apps.iam.models import Organisation, Role, User, UserRole
from apps.iam.testing import organisation_of_kind
from apps.licensing import checklists, committees, selectors
from apps.licensing.models import CommitteeRound, Licence
from apps.manufacturing import issue, tasks
from apps.person.tests.factories import make_person
from apps.workflow import approvals, engine, licence_apps
from apps.workflow.enums import ApplicationState, ApplicationType, StepStatus, TaskStatus
from apps.workflow.models import Application, ApprovalPolicy, ApprovalTask

from . import factories as f

pytestmark = pytest.mark.django_db
S = ApplicationState
MFR = ApplicationType.MANUFACTURER_LICENCE
CIT = "/api/v1/citizen/licence-applications/"
EMAIL = "info@padma-ev.example"
RETURN_REASON = "মডেলের বিবরণীতে ব্রেকের তথ্য অসম্পূর্ণ, ঠিক করে দিন।"


def client(user: Any) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


def code_of(call: Any) -> str:
    with pytest.raises(BusinessRuleError) as exc:
        call()
    return exc.value.code


@pytest.fixture
def admin(admin_user):
    for command in (
        "seed_permissions",
        "seed_roles",
        "seed_rules",
        "seed_fees",
        "seed_policies",
        "seed_checklist_templates",
    ):
        call_command(command, verbosity=0)
    return admin_user


@pytest.fixture
def person(admin):
    return make_person(admin, name_bn="তানভীর আহসান", name_en="TANVIR AHSAN", mobile="01712458790")


@pytest.fixture
def citizen(person, django_user_model):
    return django_user_model.objects.create_user(
        "tanvir@example.com", None, user_type="CITIZEN", person=person
    )


@pytest.fixture
def speedometer(admin):
    return f.make_speedometer(admin)


@pytest.fixture
def staff(django_user_model, admin):
    def make(email: str, role: str, org: str = "DSCC"):
        user = django_user_model.objects.create_user(
            email, "pw-12345-test", user_type="STAFF", organisation=organisation_of_kind(org)
        )
        UserRole.objects.create(user=user, role=Role.objects.get(code=role))
        return user

    return make


@pytest.fixture
def trio(admin, staff):
    committee = committees.save_committee(
        actor=admin, name_bn="প্রস্তুতকারক কমিটি", name_en="Maker committee",
        purpose="MANUFACTURER",
    )  # fmt: skip
    seats = {
        "CHAIR": staff("chair@committee.local", "committee_chair", "COMMITTEE"),
        "SECRETARY": staff("secretary@committee.local", "committee_member", "COMMITTEE"),
        "MEMBER": staff("member@dscc.local", "committee_member"),
    }
    for role, user in seats.items():
        committees.add_member(actor=admin, committee=committee, user_id=user.pk, role=role)
    return seats


@pytest.fixture
def officer(staff):
    return staff("verifier@dscc.local", "licence_verification_officer")


@pytest.fixture
def issuer(staff):
    return staff("issuer@dscc.local", "licence_issuer")


@pytest.fixture
def emitted(monkeypatch):
    seen: list[tuple[str, dict]] = []
    real = events.emit

    def record(code: str, payload: Any = None, actor: Any = None, **kw: Any) -> Any:
        seen.append((code, dict(payload or {})))
        return real(code, payload=payload, actor=actor, **kw)

    monkeypatch.setattr(events, "emit", record)
    return seen


def codes(emitted: list[tuple[str, dict]]) -> list[str]:
    return [code for code, _ in emitted if code.startswith("manufacturer.")]


# ------------------------------------------------------------------ the path


def round_of(app: Application) -> CommitteeRound:
    return CommitteeRound.objects.filter(application=app).order_by("-number")[0]


def vote_all(round_: CommitteeRound, trio: dict, choice: str = "APPROVE", remarks: str = ""):
    for user in trio.values():
        committees.vote(actor=user, round=round_, choice=choice, remarks=remarks)


def submitted(admin, citizen, person, speedometer) -> Application:
    app = licence_apps.create(actor=citizen, type=MFR, applicant=person)
    invoices.mock_pay(actor=admin, invoice_id=app.invoices.get(status="UNPAID").pk)
    app.refresh_from_db()
    f.fill(citizen, app, speedometer)
    f.attach_required(citizen, app)
    licence_apps.submit(actor=citizen, application=app)
    app.refresh_from_db()
    return app


def forward(officer: Any, app: Application) -> None:
    for doc in app.documents.all():
        approvals.verify_document(actor=officer, application=app, document=doc, status="VERIFIED")
    task = ApprovalTask.objects.get(application=app, status=TaskStatus.PENDING)
    approvals.approve(actor=officer, task=task, comment="ok")
    app.refresh_from_db()


def post_visit(admin, citizen, person, speedometer, officer, trio) -> Application:
    """Verified and approved by the documents round: the post-visit round is open."""
    app = submitted(admin, citizen, person, speedometer)
    forward(officer, app)
    round_ = round_of(app)
    vote_all(round_, trio)
    committees.decide(actor=trio["CHAIR"], round=round_, decision="APPROVE")
    app.refresh_from_db()
    assert round_of(app).purpose == "POST_VISIT"
    return app


def visit(app: Application, trio: dict) -> None:
    booked = committees.schedule_visit(
        actor=trio["SECRETARY"], round=round_of(app), day=timezone.localdate(), location="শ্যামপুর"
    )
    app.refresh_from_db()
    assert app.state == S.VISIT_SCHEDULED
    committees.record_visit(actor=trio["SECRETARY"], round=round_of(app), status="DONE")
    booked.refresh_from_db()
    app.refresh_from_db()
    assert booked.status == "DONE" and app.state == S.UNDER_COMMITTEE_REVIEW


def answers(run: Any, user: Any, override: dict[str, Any]) -> list[dict[str, Any]]:
    """Passing answers for every item (a fresh photo where one is required), with overrides."""
    out = []
    for key, item in checklists.items_of(run.template).items():
        entry: dict[str, Any] = {"item": key}
        if item.item_type == "YES_NO":
            entry["yes"] = True
        elif item.item_type == "NUMBER":
            low, high = checklists.limits_of(item, timezone.localdate())
            exact = item.target_value if item.target_value is not None else low
            entry["number"] = str(exact if exact is not None else high)
        else:
            entry["text"] = "ঠিক আছে"
        if item.photo_required:
            photo = f.make_file(user, "CHECKLIST_PHOTO", "photo.png")
            photo.mime_type = "image/png"
            photo.save(update_fields=["mime_type"])
            entry["photo"] = photo.pk
        entry.update(override.get(key, {}))
        out.append(entry)
    return out


def run_checklist(app: Application, user: Any, kind: str, **override: Any):
    run = checklists.start_run(actor=user, application=app, kind=kind)
    checklists.save_answers(actor=user, run=run, answers=answers(run, user, override))
    return checklists.sign(actor=user, run=run)


def inspected(app: Application, trio: dict) -> None:
    visit(app, trio)
    for kind in ("FACTORY", "MODEL_TEST"):
        assert run_checklist(app, trio["SECRETARY"], kind).result == "PASS"


def approve_post_visit(app: Application, trio: dict, quota: int | None = 40) -> CommitteeRound:
    round_ = round_of(app)
    vote_all(round_, trio)
    committees.decide(actor=trio["CHAIR"], round=round_, decision="APPROVE", quota=quota)
    app.refresh_from_db()
    return round_


def pay_licence_fee(admin: Any, app: Application) -> None:
    invoice = app.invoices.get(status="UNPAID")
    assert invoice.lines.get().code == "MFR_LIC"
    invoices.mock_pay(actor=admin, invoice_id=invoice.pk)
    app.refresh_from_db()


@pytest.fixture
def waiting(admin, citizen, person, speedometer, officer, trio):
    """Approved with a quota of 40 and paid: waiting for the licence."""
    app = post_visit(admin, citizen, person, speedometer, officer, trio)
    inspected(app, trio)
    approve_post_visit(app, trio)
    pay_licence_fee(admin, app)
    assert app.state == S.AWAITING_ISSUE
    return app


def nothing_issued(app: Application) -> bool:
    return (
        not Licence.objects.filter(source_application=app).exists()
        and not Manufacturer.objects.filter(name_en="Padma E-Vehicle Limited").exists()
        and not Organisation.objects.filter(name_en="Padma E-Vehicle Limited").exists()
        and not User.objects.filter(email=EMAIL).exists()
    )


# ------------------------------------------------------------------ the visit and the decision


def test_the_post_visit_approval_needs_the_visit_the_checklists_and_a_quota(
    admin, citizen, person, speedometer, officer, trio, emitted
):
    app = post_visit(admin, citizen, person, speedometer, officer, trio)
    round_ = round_of(app)
    vote_all(round_, trio)
    chair = trio["CHAIR"]

    def decide(quota: int | None = 40) -> str:
        return code_of(
            lambda: committees.decide(actor=chair, round=round_, decision="APPROVE", quota=quota)
        )

    assert [b["gate"] for b in approvals.gate_failures(app, round_.step)] == [
        "VISIT_DONE",
        "CHECKLISTS_PASSED",
    ]
    assert decide() == "VISIT_DONE"
    visit(app, trio)
    assert decide() == "CHECKLISTS_PASSED"
    run_checklist(app, trio["SECRETARY"], "FACTORY")
    assert decide() == "CHECKLISTS_PASSED"  # the model test is still missing
    run_checklist(app, trio["SECRETARY"], "MODEL_TEST")
    assert decide(None) == "COMMITTEE_QUOTA_REQUIRED"
    assert codes(emitted) == []  # nothing told the applicant yet

    committees.decide(actor=chair, round=round_, decision="APPROVE", quota=40)
    app.refresh_from_db()
    round_.refresh_from_db()
    assert app.state == S.LICENCE_FEE_DUE and round_.quota == 40
    assert codes(emitted) == ["manufacturer.decided", "manufacturer.fee_due"]
    assert AuditLog.objects.filter(
        entity="licensing.committee_round", entity_id=str(round_.pk), after__quota=40
    ).exists()


def test_the_visit_and_checklists_wait_for_the_document_approval(
    admin, citizen, person, speedometer, officer, trio
):
    app = submitted(admin, citizen, person, speedometer)
    forward(officer, app)
    round_ = round_of(app)
    assert round_.purpose == "DOCUMENTS"
    committees.schedule_visit(  # booking ahead stays allowed
        actor=trio["SECRETARY"], round=round_, day=timezone.localdate(), location="শ্যামপুর"
    )
    for refused in (
        lambda: committees.record_visit(actor=trio["SECRETARY"], round=round_, status="DONE"),
        lambda: checklists.start_run(actor=trio["SECRETARY"], application=app, kind="FACTORY"),
    ):
        with pytest.raises(BusinessRuleError) as early:
            refused()
        assert early.value.code == "VISIT_BEFORE_DOCUMENTS"
    vote_all(round_, trio)
    committees.decide(actor=trio["CHAIR"], round=round_, decision="APPROVE")
    committees.record_visit(actor=trio["SECRETARY"], round=round_of(app), status="DONE")
    checklists.start_run(actor=trio["SECRETARY"], application=app, kind="FACTORY")


def test_only_the_member_secretary_records_the_visit_and_not_before_its_day(
    admin, citizen, person, speedometer, officer, trio
):
    app = post_visit(admin, citizen, person, speedometer, officer, trio)
    round_ = round_of(app)
    url = f"/api/v1/licensing/committee-rounds/{round_.pk}/visit-outcome/"

    def record(user: Any):
        return client(user).post(url, {"status": "DONE"}, format="json")

    none_yet = record(trio["SECRETARY"])
    assert (none_yet.status_code, none_yet.json()["code"]) == (409, "APPOINTMENT_NOT_OPEN")
    day = timezone.localdate() + timedelta(days=3)
    committees.schedule_visit(actor=trio["SECRETARY"], round=round_, day=day, location="শ্যামপুর")
    early = record(trio["SECRETARY"])
    assert early.json()["code"] == "APPOINTMENT_TOO_EARLY"
    assert record(trio["CHAIR"]).status_code == 403  # holds the right, not the seat
    assert record(officer).status_code in (403, 404)
    with time_machine.travel(timezone.now() + timedelta(days=3), tick=False):
        done = record(trio["SECRETARY"])
    assert done.status_code == 200, done.content
    assert [v["status"] for v in done.json()["visits"]] == ["DONE"]


def test_only_the_committee_answers_for_the_checklists_and_no_visit_may_be_left_booked(
    admin, citizen, person, speedometer, officer, trio, staff
):
    app = post_visit(admin, citizen, person, speedometer, officer, trio)
    visit(app, trio)
    outsider = staff("examiner@dscc.local", "dl_examiner")
    for kind in ("FACTORY", "MODEL_TEST"):
        assert run_checklist(app, outsider, kind).result == "PASS"
    round_ = round_of(app)
    vote_all(round_, trio)

    def blocked() -> list[str]:
        return [row["gate"] for row in approvals.gate_failures(app, round_.step)]

    assert blocked() == ["CHECKLISTS_PASSED"]
    for kind in ("FACTORY", "MODEL_TEST"):
        run_checklist(app, trio["MEMBER"], kind)
    assert blocked() == []
    committees.schedule_visit(
        actor=trio["SECRETARY"], round=round_, day=timezone.localdate(), location="শ্যামপুর"
    )
    app.refresh_from_db()
    assert "VISIT_DONE" in blocked()


def test_a_company_name_longer_than_the_organisation_holds_is_refused_on_the_form(
    admin, citizen, person
):
    app = licence_apps.create(actor=citizen, type=MFR, applicant=person)
    invoices.mock_pay(actor=admin, invoice_id=app.invoices.get(status="UNPAID").pk)
    app.refresh_from_db()
    long = {**f.company(), "name_en": "A" * 151, "name_bn": "ক" * 151}
    with pytest.raises(BusinessRuleError) as exc:
        licence_apps.save_form(actor=citizen, application=app, sections={"company": long})
    assert exc.value.code == "MFR_FORM_INVALID"
    assert {"company.name_en", "company.name_bn"} <= set((exc.value.data or {})["fields"])


def test_a_reversed_licence_fee_stops_the_issue(admin, waiting, issuer, kc):
    payment = Payment.objects.get(invoice__application=waiting, invoice__lines__code="MFR_LIC")
    payments.reverse_payment(actor=admin, payment_id=payment.pk, reason="চেক ফেরত")
    waiting.refresh_from_db()
    assert code_of(lambda: issue.issue_licence(actor=issuer, application=waiting)) == (
        "MFR_FEE_NOT_PAID"
    )
    assert nothing_issued(waiting)


def test_a_usable_company_address_cannot_be_swapped_for_another(waiting, issuer, kc):
    def swap() -> None:
        issue.issue_licence(actor=issuer, application=waiting, login_email="me@officer.example")

    assert code_of(swap) == "MFR_LOGIN_EMAIL_FIXED"
    assert nothing_issued(waiting)
    issue.issue_licence(actor=issuer, application=waiting, login_email=EMAIL.upper())
    assert User.objects.filter(email=EMAIL).exists()


def test_a_broker_that_is_down_does_not_fail_the_payment(
    admin, citizen, person, speedometer, officer, trio, kc, emitted, monkeypatch,
    django_capture_on_commit_callbacks,
):  # fmt: skip
    setting.change_setting(actor=admin, key="MFR_ISSUE_STEP_ENABLED", value=False)
    app = post_visit(admin, citizen, person, speedometer, officer, trio)
    inspected(app, trio)
    approve_post_visit(app, trio)

    def down(*args: Any) -> None:
        raise ConnectionError("broker down")

    monkeypatch.setattr(tasks.issue_licence, "delay", down)
    with django_capture_on_commit_callbacks(execute=True):
        pay_licence_fee(admin, app)
    assert app.state == S.AWAITING_ISSUE
    assert "manufacturer.awaiting_issue" in codes(emitted)


def test_the_documents_round_takes_no_quota(admin, citizen, person, speedometer, officer, trio):
    app = submitted(admin, citizen, person, speedometer)
    forward(officer, app)
    round_ = round_of(app)
    assert not committees.needs_quota(round_)
    vote_all(round_, trio)
    committees.decide(actor=trio["CHAIR"], round=round_, decision="APPROVE", quota=99)
    round_.refresh_from_db()
    assert round_.quota is None


@pytest.mark.parametrize(
    ("item", "reading", "result"),
    [
        ("speedometer.reading_15", "16.50", "PASS"),  # 10 % of 15 km/h
        ("speedometer.reading_15", "16.51", "FAIL"),
        ("speedometer.reading_15", "13.49", "FAIL"),
        ("speedometer.reading_25", "27.50", "PASS"),
        ("speedometer.reading_25", "27.51", "FAIL"),
    ],
)
def test_the_model_test_fails_a_speedometer_outside_the_tolerance(
    admin, citizen, person, speedometer, officer, trio, item, reading, result
):
    app = post_visit(admin, citizen, person, speedometer, officer, trio)
    visit(app, trio)
    run_checklist(app, trio["SECRETARY"], "FACTORY")
    run = run_checklist(app, trio["SECRETARY"], "MODEL_TEST", **{item: {"number": reading}})
    assert run.result == result
    gates = [b["gate"] for b in approvals.gate_failures(app, round_of(app).step)]
    assert gates == ([] if result == "PASS" else ["CHECKLISTS_PASSED"])


def test_a_wider_tolerance_setting_passes_the_same_reading(
    admin, citizen, person, speedometer, officer, trio
):
    setting.change_setting(actor=admin, key="SPEEDOMETER_TOLERANCE_PERCENT", value=20)
    app = post_visit(admin, citizen, person, speedometer, officer, trio)
    visit(app, trio)
    run = run_checklist(
        app, trio["SECRETARY"], "MODEL_TEST", **{"speedometer.reading_15": {"number": "17.5"}}
    )
    assert run.result == "PASS"


def test_checklists_signed_before_a_return_do_not_count(
    admin, citizen, person, speedometer, officer, trio, emitted
):
    app = post_visit(admin, citizen, person, speedometer, officer, trio)
    inspected(app, trio)
    round_ = round_of(app)
    vote_all(round_, trio, "RETURN", RETURN_REASON)
    committees.decide(actor=trio["CHAIR"], round=round_, decision="RETURN", remarks=RETURN_REASON)
    app.refresh_from_db()
    assert app.state == S.RETURNED and codes(emitted) == ["manufacturer.decided"]
    approvals.resubmit(actor=citizen, application=app, note="ঠিক করা হয়েছে")
    app.refresh_from_db()
    step = round_of(app).step
    assert [b["gate"] for b in approvals.gate_failures(app, step)] == ["CHECKLISTS_PASSED"]
    for kind in ("FACTORY", "MODEL_TEST"):
        run_checklist(app, trio["SECRETARY"], kind)
    assert approvals.gate_failures(app, step) == []


# ------------------------------------------------------------------ the issue


def test_the_issuer_makes_the_company_both_licences_the_model_and_the_login_once(
    emitted, waiting, issuer, person, kc
):
    app = waiting
    assert nothing_issued(app)
    shown = issue.preview(app)
    assert shown["waiting"] and shown["quota"] == 40 and shown["login_email"] == EMAIL

    assert code_of(lambda: issue.issue_licence(actor=issuer, application=app, quota=41)) == (
        "MFR_QUOTA_FIXED"
    )
    company = issue.issue_licence(actor=issuer, application=app)
    app.refresh_from_db()
    assert app.state == S.ISSUED
    assert not app.workflow_steps.exclude(status=StepStatus.DONE).exists()

    maker = Manufacturer.objects.get(name_en="Padma E-Vehicle Limited")
    organisation = maker.organisation
    assert organisation is not None and organisation.kind == "MANUFACTURER"
    assert (maker.licence_no, maker.licence_valid_to) == (company.licence_no, company.valid_until)
    assert manufacturers.licence_valid(maker) and manufacturers.allowed_seats(maker) == [2]
    assert company.kind == "MANUFACTURER" and company.licence_no.startswith("DSCC-MFL-")
    assert company.holder_person == person and company.organisation == organisation
    approved = ApprovedModel.objects.get(manufacturer=maker)
    assert (approved.status, approved.passenger_capacity) == ("APPROVED", 2)
    model = Licence.objects.get(source_application=app, kind="MODEL")
    assert model.licence_no.startswith("DSCC-MDL-")
    assert (model.parent, model.quota_total, model.quota_used) == (company, 40, 0)
    assert model.subject == approved and company.subject == maker
    assert selectors.manufacturer_licence(organisation.pk) == company

    user = User.objects.get(email=EMAIL)
    assert user.organisation == organisation and user.user_type == "STAFF"
    assert not user.has_usable_password()
    assert [a.role.code for a in user.role_assignments.all()] == ["manufacturer_admin"]
    assert kc.call("create_user")[2]["temporary_password"] is None
    assert kc.call("execute_actions_email")[1][1] == ["UPDATE_PASSWORD", "CONFIGURE_TOTP"]
    assert codes(emitted) == [
        "manufacturer.decided",
        "manufacturer.fee_due",
        "manufacturer.awaiting_issue",
        "manufacturer.licence_issued",
    ]
    assert AuditLog.objects.filter(
        entity="workflow.application", entity_id=str(app.pk), action="ISSUE"
    ).exists()

    # again: the same licence, and nothing twice
    assert issue.issue_licence(actor=issuer, application=app) == company
    assert Licence.objects.filter(source_application=app).count() == 2
    assert kc.names().count("create_user") == 1

    # the new login can add a chassis of its approved model
    chassis = submissions.add_chassis(
        maker=maker,
        chassis_no="PDM-2026-000184",
        **components(user, "88421", model=approved.model_name),
    )
    assert chassis.manufacturer == maker and chassis.approved_model == approved


@pytest.mark.parametrize("broken", ["create_user", "execute_actions_email"])
def test_a_failed_account_leaves_nothing_behind(waiting, issuer, kc, broken):
    kc.fail = {broken}
    with pytest.raises(ServiceUnavailable):
        issue.issue_licence(actor=issuer, application=waiting)
    waiting.refresh_from_db()
    assert waiting.state == S.AWAITING_ISSUE and nothing_issued(waiting)
    if broken == "execute_actions_email":
        assert "delete_user" in kc.names()
    kc.fail = set()
    issue.issue_licence(actor=issuer, application=waiting)
    waiting.refresh_from_db()
    assert waiting.state == S.ISSUED


def test_a_taken_login_email_is_refused_and_the_issuer_corrects_it(
    waiting, issuer, kc, django_user_model
):
    django_user_model.objects.create_user(EMAIL.upper(), None, user_type="CITIZEN")
    assert issue.preview(waiting)["email_usable"] is False
    assert code_of(lambda: issue.issue_licence(actor=issuer, application=waiting)) == (
        "MFR_LOGIN_EMAIL_TAKEN"
    )
    # an account Keycloak knows and the application does not is refused as well
    kc.existing["accounts@padma-ev.example"] = {"id": "kc-old"}
    assert (
        code_of(
            lambda: issue.issue_licence(
                actor=issuer, application=waiting, login_email="accounts@padma-ev.example"
            )
        )
        == "USER_EMAIL_EXISTS"
    )
    assert not Licence.objects.filter(source_application=waiting).exists()
    issue.issue_licence(actor=issuer, application=waiting, login_email="office@padma-ev.example")
    assert User.objects.filter(email="office@padma-ev.example").exists()
    waiting.refresh_from_db()
    assert waiting.form_data["issue"]["login_email"] == "office@padma-ev.example"
    # the company's own contact address is not rewritten
    assert Manufacturer.objects.get(licence_no__startswith="DSCC-MFL").email == EMAIL


def test_only_a_paid_waiting_application_can_be_issued(
    admin, citizen, person, speedometer, officer, trio, issuer
):
    app = post_visit(admin, citizen, person, speedometer, officer, trio)
    inspected(app, trio)
    approve_post_visit(app, trio)
    assert app.state == S.LICENCE_FEE_DUE
    assert code_of(lambda: issue.issue_licence(actor=issuer, application=app)) == (
        "MFR_ISSUE_NOT_WAITING"
    )
    assert nothing_issued(app)


@pytest.mark.parametrize("taken", [False, True])
def test_with_the_issue_step_off_the_payment_issues(
    admin, citizen, person, speedometer, officer, trio, kc, emitted, django_user_model,
    django_capture_on_commit_callbacks, taken,
):  # fmt: skip
    setting.change_setting(actor=admin, key="MFR_ISSUE_STEP_ENABLED", value=False)
    app = post_visit(admin, citizen, person, speedometer, officer, trio)
    inspected(app, trio)
    approve_post_visit(app, trio)
    if taken:  # somebody signed up with the address meanwhile
        django_user_model.objects.create_user(EMAIL, None, user_type="CITIZEN")
    with django_capture_on_commit_callbacks(execute=True):
        pay_licence_fee(admin, app)
    app.refresh_from_db()
    if taken:
        assert app.state == S.AWAITING_ISSUE
        assert not Licence.objects.filter(source_application=app).exists()
        assert "manufacturer.awaiting_issue" in codes(emitted)  # the officers are told
    else:
        assert app.state == S.ISSUED
        assert Licence.objects.filter(source_application=app).count() == 2
        assert User.objects.filter(email=EMAIL).exists()
        assert "manufacturer.awaiting_issue" not in codes(emitted)


def test_an_application_without_a_committee_quota_gets_it_from_the_issuer(
    admin, citizen, person, speedometer, officer, staff, issuer, kc
):
    """An officer-decided chain (X3.2's, or an administrator's own): nobody voted a quota."""
    from apps.workflow.management.commands import seed_policies

    ApprovalPolicy.objects.filter(application_type=MFR).delete()
    assert seed_policies._seed_chain(
        MFR, "ক", "Officer chain", seed_policies._licence_steps("MFR_LIC")
    )
    cro = staff("cro@dscc.local", "cro")
    verifier = staff("clerk@dscc.local", "officer")
    app = submitted(admin, citizen, person, speedometer)
    forward(verifier, app)
    task = ApprovalTask.objects.get(application=app, status=TaskStatus.PENDING)
    approvals.approve(actor=cro, task=task, comment="ok")
    app.refresh_from_db()
    pay_licence_fee(admin, app)
    assert app.state == S.AWAITING_ISSUE and issue.preview(app)["quota"] is None
    assert code_of(lambda: issue.issue_licence(actor=issuer, application=app)) == (
        "MFR_QUOTA_REQUIRED"
    )
    issue.issue_licence(actor=issuer, application=app, quota=12)
    assert Licence.objects.get(source_application=app, kind="MODEL").quota_total == 12


# ------------------------------------------------------------------ the company e-mail


def test_the_form_refuses_a_company_email_that_already_signs_in(
    admin, citizen, person, speedometer, django_user_model
):
    app = licence_apps.create(actor=citizen, type=MFR, applicant=person)
    invoices.mock_pay(actor=admin, invoice_id=app.invoices.get(status="UNPAID").pk)
    app.refresh_from_db()
    for used in (citizen.email, citizen.email.upper()):
        with pytest.raises(BusinessRuleError) as exc:
            licence_apps.save_form(
                actor=citizen,
                application=app,
                sections={"company": {**f.company(), "contact_email": used}},
            )
        assert exc.value.code == "MFR_COMPANY_EMAIL_UNUSABLE"
        assert exc.value.data == {"fields": ["company.contact_email"]}
        assert used.lower() not in str(exc.value.message_en).lower()
    f.fill(citizen, app, speedometer)
    f.attach_required(citizen, app)
    django_user_model.objects.create_user(EMAIL, None, user_type="CITIZEN")  # taken meanwhile
    assert code_of(lambda: licence_apps.submit(actor=citizen, application=app)) == (
        "MFR_COMPANY_EMAIL_UNUSABLE"
    )


# ------------------------------------------------------------------ the API


def test_only_the_issuer_may_preview_and_issue(waiting, officer, issuer, citizen, kc, trio):
    url = f"/api/v1/manufacturing/applications/{waiting.pk}/issue/"
    for user in (officer, citizen, trio["CHAIR"]):
        assert client(user).get(url).status_code == 403
        assert client(user).post(url, {}, format="json").status_code == 403
    assert nothing_issued(waiting)
    shown = client(issuer).get(url)
    assert shown.status_code == 200 and shown.data["quota"] == 40
    done = client(issuer).post(url, {"login_email": ""}, format="json")
    assert done.status_code == 200, done.data
    assert done.data["issued"] and not done.data["waiting"]
    # the applicant sees the company licence and where the login went
    mine = client(citizen).get(f"{CIT}{waiting.pk}/").data
    assert mine["company_login"] == EMAIL
    assert mine["licence"]["licence_no"].startswith("DSCC-MFL-")


def test_another_type_of_application_is_not_found_by_the_issue_url(admin, issuer):
    app = Application.objects.create(
        application_no="DLA-T-00001",
        type=ApplicationType.DRIVING_LICENCE,
        kind="DRIVING_LICENCE",
        state=S.AWAITING_ISSUE,
        applicant_person=make_person(admin, name_bn="শিরিন আক্তার", name_en="SHIRIN AKTER"),
    )
    url = f"/api/v1/manufacturing/applications/{app.pk}/issue/"
    assert client(issuer).get(url).status_code == 404


# ------------------------------------------------------------------ the seeded chain


def test_the_seeded_chain_has_the_post_visit_round_and_replaces_the_x51_chain(admin):
    from apps.workflow.management.commands import seed_policies

    def active() -> ApprovalPolicy:
        return ApprovalPolicy.objects.get(application_type=MFR, is_active=True)

    def steps() -> list[str]:
        return list(active().steps.order_by("step_no").values_list("code", flat=True))

    wanted = [
        "SUBMIT",
        "VERIFICATION",
        "COMMITTEE_DOCUMENTS",
        "COMMITTEE_POST_VISIT",
        "LICENCE_FEE",
        "ISSUE",
    ]
    assert steps() == wanted
    fields = (
        "step_no", "mode", "min_approvals", "sla_working_days", "gates", "code", "stage_kind",
        "organisation_kind", "fee_code", "system_action", "entry_state", "done_state",
        "reject_state", "allow_reject",
    )  # fmt: skip
    data = [
        {**{name: getattr(s, name) for name in fields}, "role": s.role}
        for s in active().steps.order_by("step_no")
    ]
    assert engine.validate_policy_steps(data, MFR) == []

    old = seed_policies._licence_chain(MFR, "MFR_LIC")
    del old[3]  # X5.1's chain: no post-visit round, the documents round decides
    old[2] = {**old[2], "done_state": S.LICENCE_FEE_DUE}
    ApprovalPolicy.objects.filter(application_type=MFR).delete()
    assert seed_policies._seed_chain(MFR, "ক", "X5.1", old)
    call_command("seed_policies", verbosity=0)
    assert (steps(), active().version) == (wanted, 2)
    call_command("seed_policies", verbosity=0)
    assert active().version == 2


def test_a_visit_set_before_the_post_visit_round_shows_when_it_opens(
    admin, citizen, person, speedometer, officer, trio
):
    app = submitted(admin, citizen, person, speedometer)
    forward(officer, app)
    first = round_of(app)
    day = timezone.localdate() + timedelta(days=3)
    committees.schedule_visit(actor=trio["SECRETARY"], round=first, day=day)
    app.refresh_from_db()
    assert app.state == S.UNDER_COMMITTEE_REVIEW  # the documents are still being reviewed
    vote_all(first, trio)
    committees.decide(actor=trio["CHAIR"], round=first, decision="APPROVE")
    app.refresh_from_db()
    assert app.state == S.VISIT_SCHEDULED
