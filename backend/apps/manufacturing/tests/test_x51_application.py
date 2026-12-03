"""X5.1: the manufacturer licence application — fee first, the form's checks from the settings, the
BUET speedometer list, the papers, the per-NID limit, DSCC verification and the committee round."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import pii
from apps.core import settings_services as setting
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, File
from apps.finance import invoices
from apps.iam.models import Role, UserRole
from apps.iam.testing import organisation_for_role, organisation_of_kind
from apps.licensing import committees
from apps.licensing.models import CommitteeRound, Licence
from apps.manufacturing import services
from apps.person.tests.factories import make_person
from apps.workflow import approvals, licence_apps, required_documents
from apps.workflow.enums import ApplicationState, ApplicationType, TaskStatus
from apps.workflow.models import ApprovalPolicy, ApprovalTask

from . import factories as f

pytestmark = pytest.mark.django_db
S = ApplicationState
MFR = ApplicationType.MANUFACTURER_LICENCE
CIT = "/api/v1/citizen/licence-applications/"
OPTIONS = "/api/v1/citizen/manufacturer-options/"
SPEEDOMETERS = "/api/v1/manufacturing/speedometers/"


def client(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def code_of(call):
    with pytest.raises(BusinessRuleError) as exc:
        call()
    return exc.value.code


@pytest.fixture
def admin(admin_user):
    for cmd in ("seed_rules", "seed_fees", "seed_policies"):
        call_command(cmd, verbosity=0)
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
    def make(email, role, org="DSCC"):
        user = django_user_model.objects.create_user(
            email, "pw-12345-test", user_type="STAFF", organisation=organisation_of_kind(org)
        )
        UserRole.objects.create(user=user, role=Role.objects.get(code=role))
        return user

    return make


def opened(admin, citizen, person):
    app = licence_apps.create(actor=citizen, type=MFR, applicant=person)
    for invoice in app.invoices.filter(status="UNPAID"):
        invoices.mock_pay(actor=admin, invoice_id=invoice.pk)
    app.refresh_from_db()
    assert app.state == S.FORM_OPEN
    return app


def submitted(admin, citizen, person, speedometer):
    app = opened(admin, citizen, person)
    f.fill(citizen, app, speedometer)
    f.attach_required(citizen, app)
    licence_apps.submit(actor=citizen, application=app)
    app.refresh_from_db()
    return app


def pending_task(app):
    return ApprovalTask.objects.select_related("step").get(
        application=app, status=TaskStatus.PENDING
    )


def verify_documents(officer, app):
    for doc in app.documents.all():
        approvals.verify_document(actor=officer, application=app, document=doc, status="VERIFIED")


# ------------------------------------------------------------------ the gate


def test_nothing_opens_before_the_application_fee_is_paid(admin, citizen, person, speedometer):
    app = licence_apps.create(actor=citizen, type=MFR, applicant=person)
    assert app.state == S.APP_FEE_DUE
    assert app.invoices.get().lines.get().code == "MFR_APP"
    for call in (
        lambda: f.fill(citizen, app, speedometer),
        lambda: licence_apps.attach_documents(actor=citizen, application=app, documents={}),
        lambda: licence_apps.submit(actor=citizen, application=app),
    ):
        assert code_of(call) == "LICENCE_FORM_CLOSED"


# ------------------------------------------------------------------ the form


def test_a_saved_section_keeps_director_nids_sealed_and_shows_them_to_the_applicant(
    admin, citizen, person, speedometer
):
    app = opened(admin, citizen, person)
    app = f.fill(citizen, app, speedometer)
    stored = app.form_data["sections"]
    assert "1987456321045" not in str(app.form_data)
    assert pii.unseal(stored["owners"]["people"][0]["nid_sealed"]) == "1987456321045"
    assert stored["owners"]["people"][1]["mobile"] == "01819001245"
    assert stored["company"]["contact_mobile"] == "01712458790"
    assert stored["model"]["speedometer"] == {
        "maker": speedometer.maker,
        "model": speedometer.model_name,
        "buet_approval_no": speedometer.buet_approval_no,
    }
    body = client(citizen).get(f"{CIT}{app.pk}/").json()
    assert body["sections"]["owners"]["people"][0]["nid"] == "1987456321045"
    assert "nid_sealed" not in str(body["sections"])
    assert not AuditLog.objects.filter(after__icontains="1987456321045").exists()


def test_a_section_may_be_saved_half_filled_but_not_wrong(admin, citizen, person):
    app = opened(admin, citizen, person)

    def save(sections):
        return licence_apps.save_form(actor=citizen, application=app, sections=sections)

    assert save({"company": {"name_en": "Padma"}}).form_data["sections"]["company"] == {
        "name_en": "Padma"
    }
    for bad, field in (
        ({"company": {"contact_email": "nope"}}, "company.contact_email"),
        ({"company": {"factory_lat": 120}}, "company.factory_lat"),
        ({"model": {"seats": 3}}, "model.seats"),
        ({"model": {"horn_db": "-1"}}, "model.horn_db"),
        (
            {"owners": {"people": [{"name": "ক", "nid": "123", "mobile": "01712458790"}]}},
            "owners.0.nid",
        ),
        ({"owners": {"people": [{"name": "ক"}]}}, "owners.0.mobile"),
        ({"premises": {"a": 1}}, "premises"),
    ):
        with pytest.raises(BusinessRuleError) as exc:
            save(bad)
        assert exc.value.code == "MFR_FORM_INVALID", bad
        assert exc.value.data is not None
        assert any(name.startswith(field) for name in exc.value.data["fields"]), exc.value.data


@pytest.mark.parametrize(
    "field,key,code",
    [
        ("speed_limiter_kmh", "CHASSIS_MAX_SPEED_LIMITER_KMH", "MFR_SPEED_LIMITER_HIGH"),
        ("horn_db", "CHASSIS_MAX_HORN_DB", "MFR_HORN_HIGH"),
    ],
)
def test_the_speed_and_horn_limits_come_from_the_settings(
    admin, citizen, person, speedometer, field, key, code
):
    app = opened(admin, citizen, person)

    def save(value):
        return licence_apps.save_form(
            actor=citizen,
            application=app,
            sections={"model": f.model(speedometer, **{field: value})},
        )

    setting.change_setting(actor=admin, key=key, value="20")
    save("20")
    assert code_of(lambda: save("20.5")) == code
    setting.change_setting(actor=admin, key=key, value="30")
    save("30")


def test_a_limit_lowered_after_the_save_stops_the_submit(admin, citizen, person, speedometer):
    app = opened(admin, citizen, person)
    f.fill(citizen, app, speedometer)
    f.attach_required(citizen, app)
    setting.change_setting(actor=admin, key="CHASSIS_MAX_HORN_DB", value="35")
    assert code_of(lambda: licence_apps.submit(actor=citizen, application=app)) == "MFR_HORN_HIGH"


def test_only_a_listed_speedometer_in_force_can_be_picked(admin, citizen, person, speedometer):
    today = timezone.localdate()
    off = f.make_speedometer(admin, model_name="OFF", is_active=False)
    old = f.make_speedometer(
        admin,
        model_name="OLD",
        buet_approved_on=today - timedelta(days=400),
        valid_until=today - timedelta(days=1),
    )
    app = opened(admin, citizen, person)

    def save(picked):
        return licence_apps.save_form(
            actor=citizen,
            application=app,
            sections={"model": f.model(speedometer, speedometer_id=str(picked))},
        )

    for picked in (off.pk, old.pk, "00000000-0000-0000-0000-000000000000"):
        assert code_of(lambda picked=picked: save(picked)) == "SPEEDOMETER_NOT_LISTED"
    save(speedometer.pk)
    options = client(citizen).get(OPTIONS).json()
    assert [o["id"] for o in options["speedometers"]] == [str(speedometer.pk)]
    assert options["seats"] == [2, 4] and options["max_horn_db"] == "40"
    assert "certificate" not in options["speedometers"][0]


def test_a_speedometer_switched_off_after_the_save_stops_the_submit(
    admin, citizen, person, speedometer
):
    app = opened(admin, citizen, person)
    f.fill(citizen, app, speedometer)
    f.attach_required(citizen, app)
    services.update_speedometer(actor=admin, speedometer=speedometer, values={"is_active": False})
    code = code_of(lambda: licence_apps.submit(actor=citizen, application=app))
    assert code == "SPEEDOMETER_NOT_LISTED"


def test_a_submit_needs_all_three_sections_and_every_paper(admin, citizen, person, speedometer):
    app = opened(admin, citizen, person)
    submit = lambda: licence_apps.submit(actor=citizen, application=app)  # noqa: E731
    assert code_of(submit) == "MFR_FORM_INCOMPLETE"
    licence_apps.save_form(
        actor=citizen,
        application=app,
        sections={**f.sections(speedometer), "company": {"name_en": "Padma"}},
    )
    assert code_of(submit) == "MFR_FORM_INVALID"
    f.fill(citizen, app, speedometer)
    assert code_of(submit) == "DOCUMENTS_MISSING"
    f.attach_required(citizen, app)
    submit()


def test_the_papers_are_the_ones_of_the_setting(admin):
    required = {d.key for d in required_documents.documents_for(MFR) if d.required}
    assert required >= {
        "trade_licence", "tin_certificate", "bin_certificate", "company_registration",
        "premises_deed", "fire_safety", "environment_clearance", "product_brochure",
        "quality_control_plan", "battery_takeback", "model_photo_front", "model_photo_back",
        "model_photo_left", "model_photo_right",
    }  # fmt: skip
    others = {d.key for d in required_documents.documents_for(ApplicationType.DRIVING_LICENCE)}
    assert not others & set(required_documents.MANUFACTURER_DOCUMENTS)
    setting.change_setting(
        actor=admin, key="LICENCE_DOCS_MANUFACTURER_LICENCE", value=["fire_safety"]
    )
    assert [d.key for d in required_documents.documents_for(MFR) if d.required] == ["fire_safety"]


def test_the_review_shows_each_paper_under_its_own_name(admin, citizen, person, speedometer):
    app = submitted(admin, citizen, person, speedometer)
    body = client(admin).get(f"/api/v1/workflow/licence-applications/{app.pk}/").json()
    keys = [d["key"] for d in body["documents"]]
    assert "model_photo_front" in keys and "bin_certificate" in keys and "" not in keys
    assert body["sections"]["owners"]["people"][1]["nid"] == "6012458793"


# ------------------------------------------------------------------ the per-NID limit


def test_one_manufacturer_licence_per_nid(admin, citizen, person):
    licence_apps.create(actor=citizen, type=MFR, applicant=person)
    resp = client(citizen).post(CIT, {"type": "MANUFACTURER_LICENCE"}, format="json")
    assert resp.status_code == 422 and resp.json()["code"] == "CITIZEN_NEUTRAL_REFUSAL"
    assert code_of(lambda: licence_apps.create(actor=admin, type=MFR, applicant=person)) == (
        "NID_KIND_LIMIT_EXCEEDED"
    )
    setting.change_setting(actor=admin, key="NID_LIMIT_MANUFACTURER", value=2)
    licence_apps.create(actor=citizen, type=MFR, applicant=person)


def test_a_citizen_may_now_start_a_manufacturer_application(admin, citizen):
    resp = client(citizen).post(CIT, {"type": "MANUFACTURER_LICENCE"}, format="json")
    assert resp.status_code == 201, resp.content
    assert resp.json()["invoices"][0]["codes"] == ["MFR_APP"]


# ------------------------------------------------------------------ verification and after


def test_verification_may_return_it_and_the_resubmission_is_checked_again(
    admin, citizen, person, speedometer, staff
):
    officer = staff("verifier@dscc.local", "licence_verification_officer")
    app = submitted(admin, citizen, person, speedometer)
    assert app.state == S.UNDER_VERIFICATION
    task = pending_task(app)
    assert task.step.role.code == "licence_verification_officer"
    approvals.return_for_correction(actor=officer, task=task, reason="কারখানার ঠিকানা অসম্পূর্ণ")
    app.refresh_from_db()
    assert app.state == S.RETURNED
    licence_apps.save_form(actor=citizen, application=app, sections={"company": {"name_en": "P"}})
    app.refresh_from_db()
    code = code_of(lambda: licence_apps.submit(actor=citizen, application=app))
    assert code == "MFR_FORM_INVALID"
    # an office resubmitting for the applicant meets the same checks
    staff_resubmit = f"/api/v1/workflow/applications/{app.pk}/resubmit/"
    refused = client(admin).post(staff_resubmit, {"note": ""}, format="json")
    assert refused.status_code == 422 and refused.json()["code"] == "MFR_FORM_INVALID"
    f.fill(citizen, app, speedometer)
    app.refresh_from_db()
    licence_apps.submit(actor=citizen, application=app)
    app.refresh_from_db()
    assert app.state == S.UNDER_VERIFICATION


@pytest.mark.parametrize("company_made", [False, True])
def test_forwarding_opens_the_committee_round_and_issue_waits_for_the_company(
    admin, citizen, person, speedometer, staff, company_made
):
    officer = staff("verifier@dscc.local", "licence_verification_officer")
    chair = staff("chair@committee.local", "committee_chair", "COMMITTEE")
    committee = committees.save_committee(
        actor=admin, name_bn="প্রস্তুতকারক কমিটি", name_en="Maker committee",
        purpose="MANUFACTURER",
    )  # fmt: skip
    committees.add_member(actor=admin, committee=committee, user_id=chair.pk, role="CHAIR")
    setting.change_setting(actor=admin, key="COMMITTEE_QUORUM_PERCENT", value=1)
    app = submitted(admin, citizen, person, speedometer)
    verify_documents(officer, app)
    approvals.approve(actor=officer, task=pending_task(app), comment="ok")
    app.refresh_from_db()
    assert app.state == S.UNDER_COMMITTEE_REVIEW
    round_ = CommitteeRound.objects.get(application=app)
    assert round_.committee == committee and round_.purpose == "DOCUMENTS"

    committees.vote(actor=chair, round=round_, choice="APPROVE", remarks="")
    committees.decide(actor=chair, round=round_, decision="APPROVE")
    app.refresh_from_db()
    assert app.state == S.LICENCE_FEE_DUE
    if company_made:  # what X5.2 will put on the application
        company = organisation_for_role("manufacturer_admin")  # a sample maker
        app.form_data = {**app.form_data, "licence": {"organisation_id": str(company.pk)}}
        app.save(update_fields=["form_data"])
    invoices.mock_pay(actor=admin, invoice_id=app.invoices.get(status="UNPAID").pk)
    app.refresh_from_db()
    if company_made:
        assert app.state == S.ISSUED
        licence = Licence.objects.get(source_application=app)
        assert licence.organisation == company and licence.holder_person == person
        return
    # X5.2 makes the company; until then nothing is issued without one
    assert app.state == S.AWAITING_ISSUE
    assert not Licence.objects.filter(source_application=app).exists()


# ------------------------------------------------------------------ the seeded chain


def test_the_untouched_x32_chain_is_replaced_and_an_edited_one_is_kept(admin):
    from apps.workflow.management.commands import seed_policies

    def active():
        return ApprovalPolicy.objects.get(application_type=MFR, is_active=True)

    ApprovalPolicy.objects.filter(application_type=MFR).delete()
    generic = seed_policies._licence_steps("MFR_LIC")  # the X3.2 shape
    assert seed_policies._seed_chain(MFR, "ক", "Old", generic)
    call_command("seed_policies", verbosity=0)
    assert active().version == 2
    assert [s.code for s in active().steps.order_by("step_no")][2] == "COMMITTEE_DOCUMENTS"
    call_command("seed_policies", verbosity=0)
    assert active().version == 2

    ApprovalPolicy.objects.filter(application_type=MFR).delete()
    edited = seed_policies._licence_steps("MFR_LIC", verifier="cro")
    assert seed_policies._seed_chain(MFR, "ক", "Mine", edited)
    call_command("seed_policies", verbosity=0)
    assert active().name_en == "Mine"

    # an edit in place (the policy editor) keeps version 1 and the same steps and roles
    ApprovalPolicy.objects.filter(application_type=MFR).delete()
    assert seed_policies._seed_chain(MFR, "ক", "Edited in place", generic)
    ApprovalPolicy.objects.filter(application_type=MFR).update(updated_by=admin)
    call_command("seed_policies", verbosity=0)
    assert (active().name_en, active().version) == ("Edited in place", 1)


# ------------------------------------------------------------------ the speedometer master


def body_for(user, **changes):
    today = timezone.localdate()
    return {
        "maker": "যমুনা মিটার",
        "model_name": "JM-1",
        "buet_approval_no": "BUET/ME/2026/041",
        "buet_approved_on": str(today),
        "valid_until": str(today + timedelta(days=30)),
        "certificate": str(f.make_file(user, "SPEEDOMETER_CERT").pk),
        **changes,
    }


def test_administrators_manage_the_speedometer_list_and_nothing_is_deleted(admin, staff):
    c = client(admin)
    made = c.post(SPEEDOMETERS, body_for(admin), format="json")
    assert made.status_code == 201, made.content
    row = made.json()["id"]
    dup = c.post(SPEEDOMETERS, body_for(admin, buet_approval_no="buet/me/2026/041"), format="json")
    assert dup.status_code == 409 and dup.json()["code"] == "SPEEDOMETER_APPROVAL_TAKEN"
    wrong = body_for(admin, buet_approval_no="X-2", certificate=str(f.make_file(admin).pk))
    assert c.post(SPEEDOMETERS, wrong, format="json").json()["code"] == "FILE_NOT_FOUND"
    early = body_for(admin, buet_approval_no="X-3", valid_until="2000-01-01")
    assert c.post(SPEEDOMETERS, early, format="json").json()["code"] == "SPEEDOMETER_DATES_INVALID"
    off = c.patch(f"{SPEEDOMETERS}{row}/", {"is_active": False}, format="json")
    assert off.status_code == 200 and off.json()["is_active"] is False
    assert c.delete(f"{SPEEDOMETERS}{row}/").status_code in (403, 405)  # no delete at all
    assert AuditLog.objects.filter(entity="manufacturing.speedometer", entity_id=row).count() == 2

    reader = client(staff("reader@dscc.local", "licence_verification_officer"))
    assert reader.get(SPEEDOMETERS).status_code == 200
    assert reader.post(SPEEDOMETERS, body_for(admin), format="json").status_code == 403
    cro = client(staff("cro@dscc.local", "cro"))
    assert cro.get(SPEEDOMETERS).status_code == 403


def test_the_certificate_is_read_with_the_list(admin, staff, speedometer):
    from apps.core import files

    certificate = File.objects.get(pk=speedometer.certificate_id)
    reader = staff("reader@dscc.local", "licence_verification_officer")
    other = staff("cro@dscc.local", "cro")
    assert files.can_access(reader, certificate)
    assert not files.can_access(other, certificate)
