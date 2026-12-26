"""X5.3: the company's yearly renewal, an additional model, a larger quota, the factory-visit
setting, the retired direct model creation, and who may see what."""

from datetime import date, timedelta
from typing import Any

import pytest
import time_machine
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import events
from apps.core import settings_services as setting
from apps.core.exceptions import BusinessRuleError
from apps.finance import invoices
from apps.fleet import manufacturers, submissions
from apps.fleet import services as fleet_services
from apps.fleet.enums import ManufacturerStatus
from apps.fleet.models import ApprovedModel, Manufacturer
from apps.fleet.tests.chassis_helpers import add as add_chassis
from apps.fleet.tests.chassis_helpers import components
from apps.iam.models import Permission, Role, User, UserRole
from apps.iam.services import organisations
from apps.iam.testing import organisation_of_kind
from apps.licensing import checklists, committees
from apps.licensing import jobs as licensing_jobs
from apps.licensing import selectors as licensing_selectors
from apps.licensing import services as licensing
from apps.licensing.models import CommitteeRound, Licence
from apps.manufacturing import company_apps
from apps.person.tests.factories import make_person
from apps.workflow import approvals, licence_apps
from apps.workflow.enums import ApplicationState, ApplicationType, TaskStatus
from apps.workflow.models import Application, ApprovalTask

from . import factories as f
from .test_x52_issue import answers

pytestmark = pytest.mark.django_db
S = ApplicationState
PORTAL = "/api/v1/manufacturing/portal/applications/"
RETURN_REASON = "মডেলের ব্রেকের তথ্য অসম্পূর্ণ, ঠিক করে আবার দিন।"
MODEL = "পদ্মা বাহন সুপার"


def licence_of(maker: Manufacturer) -> Licence:
    licence = company_apps.company_licence(maker)
    assert licence is not None
    return licence


def last_day(maker: Manufacturer) -> date:
    until = licence_of(maker).valid_until
    assert until is not None
    return until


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
def holder(admin):
    return make_person(admin, name_bn="তানভীর আহসান", name_en="TANVIR AHSAN", mobile="01712458790")


@pytest.fixture
def speedometer(admin):
    return f.make_speedometer(admin)


def make_company(admin: Any, holder: Any, name: str, *, valid_days: int = 200) -> Manufacturer:
    """A licensed company: organisation, record, seats and the MANUFACTURER licence held by
    ``holder`` (as X5.2 issues it)."""
    org = organisations.create_manufacturer_organisation(
        actor=admin, code=name, name_bn=f"{name} লিমিটেড", name_en=f"{name} Limited"
    )
    maker = Manufacturer.objects.create(
        name_bn=f"{name} লিমিটেড", name_en=f"{name} Limited", code=name[:20], organisation=org
    )
    manufacturers.set_capacities(actor=admin, manufacturer=maker, seats=(2, 4))
    start = timezone.localdate() - timedelta(days=365 - valid_days)
    licence = licensing.issue(
        actor=admin,
        kind="MANUFACTURER",
        holder_person=holder,
        organisation=org,
        subject=maker,
        valid_from=start,
    )
    maker.licence_no = licence.licence_no
    maker.licence_valid_to = licence.valid_until
    maker.save()
    return maker


@pytest.fixture
def maker(admin, holder):
    return make_company(admin, holder, "Padma")


def company_user(django_user_model: Any, maker: Manufacturer, email: str, role: str) -> User:
    user = django_user_model.objects.create_user(
        email, "pw-12345-test", user_type="STAFF", organisation=maker.organisation
    )
    UserRole.objects.create(user=user, role=Role.objects.get(code=role))
    return user


@pytest.fixture
def boss(django_user_model, maker):
    return company_user(django_user_model, maker, "boss@padma.example", "manufacturer_admin")


@pytest.fixture
def staff(django_user_model, admin):
    def make(email: str, role: str, org: str = "DSCC") -> User:
        user = django_user_model.objects.create_user(
            email, "pw-12345-test", user_type="STAFF", organisation=organisation_of_kind(org)
        )
        UserRole.objects.create(user=user, role=Role.objects.get(code=role))
        return user

    return make


@pytest.fixture
def officer(staff):
    return staff("verifier@dscc.local", "licence_verification_officer")


@pytest.fixture
def cro(staff):
    return staff("cro@dscc.local", "cro")


@pytest.fixture
def renewal_officer(staff):
    return staff("renewals@dscc.local", "officer")


@pytest.fixture
def trio(admin, staff):
    committee = committees.save_committee(
        actor=admin, name_bn="মডেল কমিটি", name_en="Model committee", purpose="MODEL"
    )
    seats = {
        "CHAIR": staff("chair@committee.local", "committee_chair", "COMMITTEE"),
        "SECRETARY": staff("secretary@committee.local", "committee_member", "COMMITTEE"),
        "MEMBER": staff("member@dscc.local", "committee_member"),
    }
    for role, user in seats.items():
        committees.add_member(actor=admin, committee=committee, user_id=user.pk, role=role)
    return seats


@pytest.fixture
def emitted(monkeypatch):
    seen: list[tuple[str, dict]] = []
    real = events.emit

    def record(code: str, payload: Any = None, actor: Any = None, **kw: Any) -> Any:
        seen.append((code, dict(payload or {})))
        return real(code, payload=payload, actor=actor, **kw)

    monkeypatch.setattr(events, "emit", record)
    return seen


# ------------------------------------------------------------------ steps


def pay(admin: Any, app: Application, fee: str) -> None:
    invoice = app.invoices.get(status="UNPAID")
    assert invoice.lines.get().code == fee
    invoices.mock_pay(actor=admin, invoice_id=invoice.pk)
    app.refresh_from_db()


def verify(officer: Any, app: Application) -> None:
    for doc in app.documents.all():
        approvals.verify_document(actor=officer, application=app, document=doc, status="VERIFIED")
    task = ApprovalTask.objects.get(application=app, status=TaskStatus.PENDING)
    approvals.approve(actor=officer, task=task, comment="ok")
    app.refresh_from_db()


def round_of(app: Application) -> CommitteeRound:
    return CommitteeRound.objects.filter(application=app).order_by("-number")[0]


def decide(
    app: Application,
    trio: dict,
    quota: int | None = None,
    decision: str = "APPROVE",
    remarks: str = "",
) -> None:
    round_ = round_of(app)
    for user in trio.values():
        committees.vote(actor=user, round=round_, choice=decision, remarks=remarks)
    committees.decide(
        actor=trio["CHAIR"], round=round_, decision=decision, quota=quota, remarks=remarks
    )
    app.refresh_from_db()


def model_test(app: Application, member: User, **override: Any) -> str:
    run = checklists.start_run(actor=member, application=app, kind="MODEL_TEST")
    checklists.save_answers(actor=member, run=run, answers=answers(run, member, override))
    return checklists.sign(actor=member, run=run).result


def submit_model(
    admin: Any, boss: User, maker: Manufacturer, speedometer: Any, officer: Any, name: str = MODEL
) -> Application:
    """A new-model application up to the open committee round."""
    app = company_apps.start(actor=boss, maker=maker, kind="NEW_MODEL")
    pay(admin, app, "MODEL_APP")
    licence_apps.save_form(
        actor=boss,
        application=app,
        sections={"model": f.model(speedometer, model_name=name, seats=4)},
    )
    f.attach_required(boss, app)
    licence_apps.submit(actor=boss, application=app)
    app.refresh_from_db()
    verify(officer, app)
    assert app.state == S.UNDER_COMMITTEE_REVIEW and round_of(app).purpose == "MODEL"
    return app


def approved(
    admin, boss, maker, speedometer, officer, trio, quota: int = 3, name: str = MODEL
) -> Licence:
    app = submit_model(admin, boss, maker, speedometer, officer, name)
    assert model_test(app, trio["SECRETARY"]) == "PASS"
    decide(app, trio, quota)
    assert app.state == S.ISSUED, app.state
    return Licence.objects.get(source_application=app, kind="MODEL")


def submit_increase(
    admin: Any, boss: User, maker: Manufacturer, officer: Any, licence: Licence
) -> Application:
    app = company_apps.start(
        actor=boss, maker=maker, kind="QUOTA_INCREASE", model_licence_id=licence.pk
    )
    pay(admin, app, "MODEL_APP")
    licence_apps.save_form(
        actor=boss, application=app, sections={"quota": {"requested": 20, "reason": "চাহিদা"}}
    )
    f.attach_required(boss, app)
    licence_apps.submit(actor=boss, application=app)
    app.refresh_from_db()
    verify(officer, app)
    return app


# ------------------------------------------------------------------ a second model


def test_a_company_gets_a_second_model_approved(
    admin, boss, maker, speedometer, officer, trio, emitted
):
    licence = approved(admin, boss, maker, speedometer, officer, trio, quota=25)
    app = licence.source_application
    assert app is not None
    company = licence_of(maker)
    assert licence.parent == company and licence.quota_total == 25 and licence.quota_used == 0
    assert licence.holder_person == company.holder_person
    model = ApprovedModel.objects.get(manufacturer=maker, model_name=MODEL)
    assert licence.subject_id == model.pk and model.status == "APPROVED"
    assert model.passenger_capacity == 4
    assert app.application_no.startswith("MDA-")
    assert [c for c, _ in emitted if c.startswith("manufacturer.")] == [
        "manufacturer.model_licensed"
    ]
    # the new model is usable for chassis at once
    add_chassis(boss, maker, "0001", model=MODEL)


def test_a_new_model_needs_a_passed_model_test(admin, boss, maker, speedometer, officer, trio):
    app = submit_model(admin, boss, maker, speedometer, officer)
    assert code_of(lambda: decide(app, trio, 10)) == "CHECKLISTS_PASSED"


def test_a_committee_member_reaches_the_model_test_without_a_visit(
    admin, boss, maker, speedometer, officer, trio, staff
):
    app = submit_model(admin, boss, maker, speedometer, officer)
    code = ("checklist.fill",)
    assert licensing_selectors.reaches_application(trio["SECRETARY"], code, app.pk)
    stranger = staff("other@committee.local", "committee_member", "COMMITTEE")
    assert not licensing_selectors.reaches_application(stranger, code, app.pk)


def test_the_chair_must_set_the_quota(admin, boss, maker, speedometer, officer, trio):
    app = submit_model(admin, boss, maker, speedometer, officer)
    model_test(app, trio["SECRETARY"])
    assert committees.needs_quota(round_of(app))
    assert code_of(lambda: decide(app, trio, None)) == "COMMITTEE_QUOTA_REQUIRED"


@pytest.mark.parametrize("required", [False, True])
def test_the_factory_visit_follows_the_setting(
    admin, boss, maker, speedometer, officer, trio, required
):
    setting.change_setting(actor=admin, key="MODEL_APPROVAL_REQUIRES_VISIT", value=required)
    app = submit_model(admin, boss, maker, speedometer, officer)
    model_test(app, trio["SECRETARY"])
    if not required:
        decide(app, trio, 5)
        assert app.state == S.ISSUED
        return
    assert code_of(lambda: decide(app, trio, 5)) == "VISIT_DONE"
    committees.schedule_visit(
        actor=trio["SECRETARY"], round=round_of(app), day=timezone.localdate(), location="শ্যামপুর"
    )
    committees.record_visit(actor=trio["SECRETARY"], round=round_of(app), status="DONE")
    app.refresh_from_db()
    # the factory checklist is needed too once the visit is required
    assert code_of(lambda: decide(app, trio, 5)) == "CHECKLISTS_PASSED"
    run = checklists.start_run(actor=trio["SECRETARY"], application=app, kind="FACTORY")
    checklists.save_answers(
        actor=trio["SECRETARY"], run=run, answers=answers(run, trio["SECRETARY"], {})
    )
    checklists.sign(actor=trio["SECRETARY"], run=run)
    decide(app, trio, 5)
    assert app.state == S.ISSUED


def test_a_refused_model_tells_the_company_and_makes_nothing(
    admin, boss, maker, speedometer, officer, trio, emitted
):
    app = submit_model(admin, boss, maker, speedometer, officer)
    decide(app, trio, decision="REJECT", remarks=RETURN_REASON)
    assert app.state == S.REJECTED
    assert not ApprovedModel.objects.filter(model_name=MODEL).exists()
    assert "manufacturer.model_decided" in [c for c, _ in emitted]


def test_a_model_name_is_applied_for_once(admin, boss, maker, speedometer, officer, trio):
    approved(admin, boss, maker, speedometer, officer, trio)
    app = company_apps.start(actor=boss, maker=maker, kind="NEW_MODEL")
    pay(admin, app, "MODEL_APP")
    save = lambda name, seats: licence_apps.save_form(  # noqa: E731
        actor=boss,
        application=app,
        sections={"model": f.model(speedometer, model_name=name, seats=seats)},
    )
    assert code_of(lambda: save(MODEL, 4)) == "MFR_MODEL_NAME_TAKEN"
    manufacturers.set_capacities(actor=admin, manufacturer=maker, seats=[4])
    assert code_of(lambda: save("অন্য মডেল", 2)) == "SEATS_NOT_ALLOWED"
    assert (
        code_of(
            lambda: licence_apps.save_form(
                actor=boss, application=app, sections={"quota": {"requested": 4}}
            )
        )
        == "MFR_FORM_INVALID"
    )


def test_a_model_without_a_licence_gets_one_through_an_application(
    admin, boss, maker, speedometer, officer, trio
):
    row = fleet_services.create_model(
        actor=admin, manufacturer_id=maker.pk, passenger_capacity=4, model_name=MODEL
    )
    licence = approved(admin, boss, maker, speedometer, officer, trio)
    assert licence.subject_id == row.pk
    assert ApprovedModel.objects.filter(manufacturer=maker, model_name=MODEL).count() == 1


# ------------------------------------------------------------------ the quota


def test_a_used_up_model_licence_closes_and_a_larger_quota_opens_it_again(
    admin, boss, maker, speedometer, officer, trio
):
    licence = approved(admin, boss, maker, speedometer, officer, trio, quota=2)
    licence = licensing.use_quota(actor=boss, licence=licence, count=2)
    assert licence.status == "CLOSED" and not licensing_selectors.is_valid(licence)
    app = submit_increase(admin, boss, maker, officer, licence)
    # no model test unless the committee asks
    decide(app, trio, quota=5)
    assert app.state == S.ISSUED
    licence.refresh_from_db()
    assert licence.status == "ACTIVE" and licence.quota_total == 7 and licence.quota_used == 2
    assert licence.events.filter(type="QUOTA_RAISED").count() == 1
    # the stage run again adds nothing
    licensing.raise_quota(actor=None, licence=licence, count=5, application=app)
    licence.refresh_from_db()
    assert licence.quota_total == 7
    assert Licence.objects.filter(kind="MODEL", organisation=maker.organisation).count() == 1


def test_a_committee_that_starts_a_model_test_for_an_increase_must_see_it_pass(
    admin, boss, maker, speedometer, officer, trio
):
    licence = approved(admin, boss, maker, speedometer, officer, trio)
    app = submit_increase(admin, boss, maker, officer, licence)
    checklists.start_run(actor=trio["SECRETARY"], application=app, kind="MODEL_TEST")
    assert code_of(lambda: decide(app, trio, 5)) == "CHECKLISTS_PASSED"


def test_one_open_quota_request_a_model_and_only_for_the_companys_own(
    admin, boss, maker, speedometer, officer, trio, holder, django_user_model
):
    licence = approved(admin, boss, maker, speedometer, officer, trio)
    start = lambda: company_apps.start(  # noqa: E731
        actor=boss, maker=maker, kind="QUOTA_INCREASE", model_licence_id=licence.pk
    )
    start()
    assert code_of(start) == "MFR_APPLICATION_OPEN"
    other = make_company(admin, holder_two(admin), "Meghna")
    stranger = company_user(django_user_model, other, "x@meghna.example", "manufacturer_admin")
    assert (
        code_of(
            lambda: company_apps.start(
                actor=stranger, maker=other, kind="QUOTA_INCREASE", model_licence_id=licence.pk
            )
        )
        == "MFR_MODEL_LICENCE_INVALID"
    )


def holder_two(admin: Any) -> Any:
    return make_person(admin, name_bn="শারমিন আক্তার", name_en="SHARMIN AKTER", mobile="01812001245")


# ------------------------------------------------------------------ renewal and expiry


def renew(admin, boss, maker, renewal_officer, cro) -> Application:
    app = company_apps.start(actor=boss, maker=maker, kind="RENEWAL")
    pay(admin, app, "MFR_RENEW")
    licence_apps.attach_documents(
        actor=boss,
        application=app,
        documents={d: [f.make_file(boss).pk] for d in licence_apps.missing_documents(app)},
    )
    licence_apps.submit(actor=boss, application=app)
    app.refresh_from_db()
    verify(renewal_officer, app)
    task = ApprovalTask.objects.get(application=app, status=TaskStatus.PENDING)
    approvals.approve(actor=cro, task=task, comment="ok")
    app.refresh_from_db()
    assert app.state == S.ISSUED, app.state
    return app


def test_the_company_administrator_who_applied_is_told_too(
    admin, boss, maker, django_user_model, holder
):
    """Walk 2026-12-26 (B-099): only the licence's holder heard of a decision or a return."""
    from apps.notify import audiences, catalogue, services

    clerk = company_user(django_user_model, maker, "clerk2@padma.example", "manufacturer_user")
    other = make_company(admin, holder_two(admin), "Meghna")
    stranger = company_user(django_user_model, other, "y@meghna.example", "manufacturer_admin")
    app = company_apps.start(actor=boss, maker=maker, kind="RENEWAL")
    ctx = catalogue._application_context(app)
    told = [r for r in audiences.resolve("APPLICANT", ctx) if r.user is not None]
    assert boss in [r.user for r in told]
    assert not {clerk, stranger} & {r.user for r in told}
    mine = next(r for r in told if r.user == boss)
    link = services._recipient_values(ctx, mine)["link"]
    assert link.endswith(f"/officer/manufacturer/applications/{app.pk}")
    ctx.applicant = None  # a change of an appointment that only its new officers hear of
    assert audiences.resolve("APPLICANT", ctx) == []


def test_a_renewal_extends_from_the_old_expiry(admin, boss, maker, renewal_officer, cro):
    old = last_day(maker)
    app = renew(admin, boss, maker, renewal_officer, cro)
    licence = licence_of(maker)
    maker.refresh_from_db()
    assert licence.valid_until is not None and licence.valid_until > old
    # one more validity, from the day after the old last day
    from apps.licensing import numbers

    assert licence.valid_until == numbers.valid_until("MANUFACTURER", old + timedelta(days=1))
    assert maker.licence_valid_to == licence.valid_until
    assert app.applicant_person == licence.holder_person


def test_an_expired_licence_blocks_chassis_and_models_until_it_is_renewed(
    admin, boss, maker, speedometer, officer, trio, renewal_officer, cro
):
    approved(admin, boss, maker, speedometer, officer, trio)
    last = last_day(maker)
    # uploaded now: the file store refuses a request signed on a travelled clock
    parts = components(boss, "0009", model=MODEL)
    with time_machine.travel(last + timedelta(days=3)):
        licensing_jobs.expire_due()
        manufacturers.expire_licences()
        maker.refresh_from_db()
        assert maker.status == ManufacturerStatus.SUSPENDED and maker.suspended_for_expiry
        add = lambda: submissions.add_chassis(maker=maker, chassis_no="CH-0009", **parts)  # noqa: E731
        assert code_of(add) == "MANUFACTURER_LICENCE_INVALID"
        assert (
            code_of(lambda: company_apps.start(actor=boss, maker=maker, kind="NEW_MODEL"))
            == "MFR_COMPANY_LICENCE_INVALID"
        )
        renew(admin, boss, maker, renewal_officer, cro)
        maker.refresh_from_db()
        assert maker.status == ManufacturerStatus.ACTIVE and not maker.suspended_for_expiry
        add()


def test_a_renewal_does_not_lift_a_suspension_an_administrator_set(
    admin, boss, maker, renewal_officer, cro
):
    fleet_services.update_manufacturer(
        actor=admin, manufacturer=maker, status=ManufacturerStatus.SUSPENDED
    )
    renew(admin, boss, maker, renewal_officer, cro)
    maker.refresh_from_db()
    assert maker.status == ManufacturerStatus.SUSPENDED


def test_the_company_users_are_reminded_before_the_licence_ends(admin, boss, maker, emitted):
    last = last_day(maker)
    days = licensing_jobs.reminder_days(timezone.localdate())
    assert days
    licensing_jobs.remind_expiring(last - timedelta(days=days[0]))
    assert "licence.expiring" in [c for c, _ in emitted]


def test_a_company_whose_licence_names_no_person_can_still_apply(
    admin, boss, maker, speedometer, officer, trio, renewal_officer, cro
):
    """A licence recorded from the administrator's data (W4.1) has no holder person."""
    Licence.objects.filter(organisation=maker.organisation).update(holder_person=None)
    licence = approved(admin, boss, maker, speedometer, officer, trio)
    assert licence.holder_person is None
    renew(admin, boss, maker, renewal_officer, cro)


# ------------------------------------------------------------------ the portal API


def test_the_portal_starts_pays_and_shows_the_remaining_quota(
    admin, boss, maker, speedometer, officer, trio
):
    c = client(boss)
    made = c.post(PORTAL, {"kind": "NEW_MODEL"}, format="json")
    assert made.status_code == 201, made.content
    app_id = made.json()["id"]
    assert made.json()["state"] == "APP_FEE_DUE" and made.json()["model_change"] == "NEW_MODEL"
    channels = c.get(PORTAL + "pay-channels/").json()["channels"]
    started = c.post(f"{PORTAL}{app_id}/pay/", {"channel": channels[0]["code"]}, format="json")
    assert started.status_code == 201, started.content
    assert started.json()["redirect_url"]
    due = c.get(f"{PORTAL}{app_id}/").json()["invoices"][0]
    assert due["last_payment"]["payment_no"] == started.json()["payment_no"]  # B-098
    licence = approved(admin, boss, maker, speedometer, officer, trio, quota=4, name="পদ্মা কার্গো")
    licensing.use_quota(actor=boss, licence=licence, count=1)
    overview = c.get(PORTAL + "overview/").json()
    row = next(m for m in overview["models"] if m["model_name"] == "পদ্মা কার্গো")
    assert row["licence"]["remaining"] == 3 and row["licence"]["can_increase"]
    assert overview["licence"]["valid"] is True
    assert {a["id"] for a in overview["applications"]} >= {app_id}
    options = c.get(PORTAL + "options/").json()
    assert options["seats"] == [2, 4] and options["speedometers"]


def test_only_the_company_admin_applies_and_other_companies_see_nothing(
    admin, boss, maker, django_user_model, holder
):
    clerk = company_user(django_user_model, maker, "clerk@padma.example", "manufacturer_user")
    assert client(clerk).post(PORTAL, {"kind": "NEW_MODEL"}, format="json").status_code == 403
    app = company_apps.start(actor=boss, maker=maker, kind="NEW_MODEL")
    assert client(clerk).get(f"{PORTAL}{app.pk}/").status_code == 200
    other = make_company(admin, holder_two(admin), "Meghna")
    stranger = company_user(django_user_model, other, "x@meghna.example", "manufacturer_admin")
    theirs = client(stranger)
    assert theirs.get(f"{PORTAL}{app.pk}/").status_code == 404
    for action, body in (("submit", None), ("withdraw", {"reason": "no"})):
        assert theirs.post(f"{PORTAL}{app.pk}/{action}/", body, format="json").status_code == 404
    assert theirs.get(PORTAL + "overview/").json()["applications"] == []
    dscc = django_user_model.objects.create_user("d@dscc.local", "pw-12345-test", user_type="STAFF")
    assert client(dscc).get(PORTAL + "overview/").status_code == 403


def test_a_company_user_attaches_only_its_own_uploads(admin, boss, maker):
    app = company_apps.start(actor=boss, maker=maker, kind="NEW_MODEL")
    pay(admin, app, "MODEL_APP")
    theirs = f.make_file(admin)
    key = licence_apps.missing_documents(app)[0]
    assert (
        code_of(
            lambda: licence_apps.attach_documents(
                actor=boss, application=app, documents={key: [theirs.pk]}
            )
        )
        == "FILE_NOT_FOUND"
    )


def test_the_direct_model_creation_and_the_interim_review_are_gone(admin, boss, maker):
    c = client(boss)
    body = {"model_name": "Zip", "seats": 4}
    refused = c.post("/api/v1/fleet/portal/models/", body, format="json")
    assert refused.status_code in (403, 405)  # nothing declares a permission for it
    assert client(admin).get("/api/v1/fleet/model-review/").status_code == 404
    assert not ApprovedModel.objects.filter(model_name="Zip").exists()
    assert not Permission.objects.filter(code="model.review", is_active=True).exists()
    assert not hasattr(submissions, "add_model")


def test_the_licence_holder_reads_but_does_not_change_the_companys_model_application(
    admin, boss, maker, holder, django_user_model
):
    app = company_apps.start(actor=boss, maker=maker, kind="NEW_MODEL")
    owner = django_user_model.objects.create_user("owner@example.com", None, user_type="CITIZEN")
    owner.person = holder
    owner.save(update_fields=["person"])
    c = client(owner)
    url = f"/api/v1/citizen/licence-applications/{app.pk}/"
    assert c.get(url).status_code == 200
    refused = c.post(f"{url}withdraw/", {"reason": "না"}, format="json")
    assert refused.json()["code"] == "MFR_APPLICATION_IN_PORTAL"
    app.refresh_from_db()
    assert app.state == S.APP_FEE_DUE


def test_a_larger_quota_is_not_given_to_a_suspended_company(
    admin, boss, maker, speedometer, officer, trio
):
    licence = approved(admin, boss, maker, speedometer, officer, trio)
    app = submit_increase(admin, boss, maker, officer, licence)
    fleet_services.update_manufacturer(
        actor=admin, manufacturer=maker, status=ManufacturerStatus.SUSPENDED
    )
    assert code_of(lambda: decide(app, trio, 5)) == "MFR_COMPANY_LICENCE_INVALID"
    licence.refresh_from_db()
    assert licence.quota_total == 3


def test_a_model_that_is_not_approved_is_not_usable_or_offered(
    admin, boss, maker, django_user_model
):
    row = fleet_services.create_model(
        actor=admin, manufacturer_id=maker.pk, passenger_capacity=4, model_name="Zip"
    )
    row.status = "WITHDRAWN"  # what the migration makes of a model left pending
    row.save(update_fields=["status"])
    assert (
        code_of(
            lambda: submissions.add_chassis(
                actor=boss, maker=maker, chassis_no="PDM-0700", motor_no="MT-0700", model="Zip"
            )
        )
        == "CHASSIS_MODEL_UNKNOWN"
    )
    citizen = django_user_model.objects.create_user("cz@example.com", None, user_type="CITIZEN")
    names = [m["model_name"] for m in client(citizen).get("/api/v1/citizen/models/").json()]
    assert "Zip" not in names


def test_the_upgrade_takes_the_retired_review_right_out_of_every_role(admin):
    """A role still holding a retired right cannot be given by an administrator (the ceiling)."""
    from importlib import import_module

    from django.apps import apps

    from apps.iam.models import RolePermission

    permission = Permission.objects.create(
        code="model.review", module="manufacturer", kind="ACTION", name_bn="x", name_en="x"
    )
    role = Role.objects.get(code="cro")
    RolePermission.objects.create(role=role, permission=permission)
    migration = import_module("apps.iam.migrations.0021_x53_retire_model_review")
    migration.remove(apps, None)
    assert not RolePermission.objects.filter(permission__code="model.review").exists()
    assert not Permission.objects.get(code="model.review").is_active


def test_a_model_approval_chain_needs_a_committee_step():
    from apps.workflow import engine

    steps = [
        {
            "step_no": 1, "code": "SUBMIT", "stage_kind": "TASK", "organisation_kind": "CITIZEN",
            "done_state": "SUBMITTED", "mode": "ANY", "sla_working_days": 1,
        },
        {
            "step_no": 2, "code": "ISSUE", "stage_kind": "SYSTEM", "organisation_kind": "SYSTEM",
            "system_action": "ISSUE_LICENCE", "done_state": "ISSUED", "mode": "ANY",
            "sla_working_days": 1,
        },
    ]  # fmt: skip
    found = engine.validate_policy_steps(steps, ApplicationType.MODEL_APPROVAL)
    assert "POLICY_MODEL_COMMITTEE" in [i["code"] for i in found]
