# ruff: noqa: F811
"""Regression tests for the findings of the Phase W5 audit (W5.1, W5.2, W5.3)."""

import io
from types import SimpleNamespace

import pytest
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext

from apps.core import language
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.finance import invoices, payments
from apps.finance.enums import PayChannel
from apps.finance.models import Receipt
from apps.workflow import (
    approval_policies,
    approvals,
    billing,
    checks,
    engine,
    form1,
    forms,
    services,
    steps,
    upload_quality,
)
from apps.workflow import selectors as wf_selectors
from apps.workflow.enums import IN_REVIEW_STATES, CheckStatus, Flag, FormSource
from apps.workflow.enums import ApplicationState as S
from apps.workflow.models import ApprovalPolicy, CheckResult
from apps.workflow.tests import factories as f
from apps.workflow.tests.factories import BASIC
from apps.workflow.tests.test_engine import legacy_chain, masters, person, world  # noqa: F401
from apps.workflow.tests.test_form1 import png
from apps.workflow.tests.test_issuance import object_store  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def fees(db):
    call_command("seed_fees", verbosity=0)


def stored(store, data: bytes, mime: str, name: str):
    file = f.app_file(mime=mime)
    store[file.object_key] = data
    file.sha256 = f"{abs(hash(name)):064x}"[:64]
    file.save()
    return file


def counter_app(world):
    return services.submit_application(actor=world.actor, application=world.fill(world.draft()))


# ================================================================== W5.1


def test_the_seeded_chain_can_be_deactivated_and_activated_again(world, person):
    admin = person("dscc_admin")
    policy = ApprovalPolicy.objects.get(
        application_type="NEW", is_active=True, op_zone__isnull=True
    )
    assert policy.steps.filter(stage_kind="PAYMENT").exists()
    approval_policies.set_active(actor=admin, policy=policy, active=False)
    again = approval_policies.set_active(actor=admin, policy=policy, active=True)
    assert again.is_active  # payment, booking and system steps have no role: not an error


def test_a_staged_chain_needs_a_deciding_step():
    chain = [
        {"step_no": 1, "stage_kind": "PAYMENT", "organisation_kind": "CITIZEN", "mode": "ANY_ONE",
         "sla_working_days": 1, "gates": []},
    ]  # fmt: skip
    codes = [i["code"] for i in engine.validate_policy_steps(chain)]
    assert "POLICY_NO_DECISION" in codes
    chain[0]["done_state"] = S.REGISTERED
    assert "POLICY_NO_DECISION" not in [i["code"] for i in engine.validate_policy_steps(chain)]


def test_the_decision_warning_reads_its_length_from_the_rule(monkeypatch):
    from apps.notify.catalogue import _decision_warning
    from apps.notify.defaults import DEFAULTS

    texts = DEFAULTS["application.decision_warning"][1]["EMAIL"]
    for body in (texts.body_bn, texts.body_en):
        assert "{{ sla_days }}" in body and "30" not in body
    from apps.core import rules

    monkeypatch.setattr(rules, "int_", lambda code, on=None: 25 if code == "DECISION_SLA_WD" else 0)
    from apps.workflow.models import Application

    app = Application.objects.create(application_no="APP-T-1", type="NEW", legal_due_on=None)
    ctx = _decision_warning({"application_id": app.pk, "days_left": 7})
    assert ctx is not None and ctx.values["sla_days"] == "25"


def test_resubmit_runs_the_checks_again(world, person, monkeypatch, legacy_chain):
    r, i = person("verification_officer"), person("police_inspector")
    from apps.workflow.tests.test_engine import open_task, submitted, verify_docs

    app = submitted(world)
    verify_docs(app)
    approvals.approve(actor=r, task=open_task(app))
    approvals.return_for_correction(
        actor=i, task=open_task(app, "police_inspector"), reason="Photos are blurred"
    )
    calls: list[object] = []

    def fake_run_all(a):
        calls.append(a.pk)
        return []

    monkeypatch.setattr(checks, "run_all", fake_run_all)
    approvals.resubmit(actor=world.actor, application=app, note="new photos")
    assert calls == [app.pk]


def test_a_paid_step_that_did_not_move_on_is_finished_by_the_retry(world, monkeypatch):
    app = counter_app(world)
    step = app.workflow_steps.get(status="ACTIVE")
    assert step.code == "FITNESS_FEE" and step.invoice_id
    real = engine.resume_payment_step
    monkeypatch.setattr(
        engine, "resume_payment_step", lambda **kw: (_ for _ in ()).throw(RuntimeError("boom"))
    )
    invoices.mock_pay(actor=world.actor, invoice_id=step.invoice_id)  # the money is kept
    step.refresh_from_db()
    assert step.status == "ACTIVE" and step.invoice.status == "PAID"
    monkeypatch.setattr(engine, "resume_payment_step", real)
    assert engine.resume_stalled_payments() == {"resumed": 1, "failed": 0}
    step.refresh_from_db()
    app.refresh_from_db()
    assert step.status == "DONE" and app.state == S.FITNESS_FEE_PAID
    assert engine.resume_stalled_payments() == {"resumed": 0, "failed": 0}  # idempotent


# ================================================================== W5.2


def test_a_bought_form_that_is_not_submitted_counts_nowhere(world):
    from apps.workflow.models import Application

    bought = world.draft()
    Application.objects.filter(pk=bought.pk).update(op_zone=world.zone)  # a zone chosen in Form-1
    other = world.unbought()
    assert steps._zone_usage(other, world.zone) == 0
    assert S.FORM_BOUGHT not in IN_REVIEW_STATES
    submitted = counter_app(world)
    Application.objects.filter(pk=submitted.pk).update(op_zone=world.zone)
    assert steps._zone_usage(other, world.zone) == 1  # only the submitted one


def test_withdraw_takes_the_invoice_lock_before_the_application_lock(world):
    app = world.unbought()
    with CaptureQueriesContext(connection) as ctx:
        services.withdraw_draft(actor=world.actor, application=app, reason="changed my mind")
    locking = [q["sql"] for q in ctx.captured_queries if "FOR UPDATE" in q["sql"]]
    first_invoice = next(i for i, q in enumerate(locking) if "finance_invoice" in q)
    first_app = next(i for i, q in enumerate(locking) if 'FROM "workflow_application"' in q)
    assert first_invoice < first_app  # the order a payment uses: no deadlock between the two


def test_a_zone_less_bought_form_belongs_to_its_creator(world, person):
    admin = person("dscc_admin", scope="ALL")
    bought = world.draft()  # created by world.actor, no zone yet
    assert not wf_selectors.scope_applications(admin).filter(pk=bought.pk).exists()
    assert wf_selectors.scope_applications(world.actor).filter(pk=bought.pk).exists()
    from apps.workflow.models import Application

    Application.objects.filter(pk=bought.pk).update(op_zone=world.zone)  # Form-1 chose a zone
    assert wf_selectors.scope_applications(admin).filter(pk=bought.pk).exists()


def test_the_report_follows_zones_for_a_zone_scoped_viewer(world, person):
    from apps.workflow.models import Application

    admin = person("dscc_admin", scope="ALL")
    mine = forms.mark_legacy_paid(actor=admin, type="NEW", basic=BASIC, remark="Receipt book 1")
    theirs = forms.mark_legacy_paid(actor=admin, type="NEW", basic=BASIC, remark="Receipt book 2")
    Application.objects.filter(pk=mine.pk).update(op_zone=world.zone)
    viewer = person("report_viewer")  # scoped to the world's zone
    visible = {r.application_id for r in forms.outside_system_rows(viewer)}
    assert visible == {mine.pk} and theirs.pk not in visible
    assert {r.application_id for r in forms.outside_system_rows(admin)} == {mine.pk, theirs.pk}


def test_a_bank_deposit_is_a_counter_form_not_an_online_one(world):
    app = world.unbought()
    invoice = billing.form_invoice(app)
    payments.record_success_direct(
        actor=world.actor, invoice_id=invoice.pk, channel=PayChannel.BANK, reference="SLIP-1"
    )
    app.refresh_from_db()
    assert app.form_purchase.source == FormSource.COUNTER


def test_the_receipt_is_made_again_when_the_number_or_the_buyer_changes(world):
    app = world.unbought()
    invoice = billing.form_invoice(app)
    invoices.mock_pay(actor=world.actor, invoice_id=invoice.pk)
    receipt = Receipt.objects.get(payment__invoice=invoice)
    marker = f.app_file()
    Receipt.objects.filter(pk=receipt.pk).update(file=marker)
    app.refresh_from_db()
    forms.update_basic(actor=world.actor, application=app, basic={**BASIC, "name_en": "NEW NAME"})
    receipt.refresh_from_db()
    assert receipt.file_id is None  # dropped: the next download renders the current data


def test_one_paper_receipt_number_takes_one_form_fee(world, person):
    operator = person("data_entry_operator")
    first = forms.start_form(actor=operator, type="NEW", channel="COUNTER", basic=BASIC)
    forms.sell_at_counter(actor=operator, application=first, method="COUNTER", receipt_no="R-77")
    second = forms.start_form(actor=operator, type="NEW", channel="COUNTER", basic=BASIC)
    with pytest.raises(BusinessRuleError) as e:
        forms.sell_at_counter(
            actor=operator, application=second, method="COUNTER", receipt_no="R-77"
        )
    assert e.value.code == "RECEIPT_DUPLICATE"
    second.refresh_from_db()
    assert second.state == S.DRAFT


def test_form_expired_has_a_default_notification():
    from apps.notify.defaults import DEFAULTS

    audiences, texts = DEFAULTS["form.expired"]
    assert audiences and {"EMAIL", "IN_APP"} <= set(texts)
    assert all(t.subject_bn and t.subject_en and t.body_bn and t.body_en for t in texts.values())


def test_every_form_write_is_audited(world, person):
    admin = person("dscc_admin")
    operator = person("data_entry_operator")
    app = forms.start_form(actor=operator, type="NEW", channel="COUNTER", basic=BASIC)
    forms.update_basic(actor=operator, application=app, basic={**BASIC, "name_en": "X"})
    forms.sell_at_counter(actor=operator, application=app, method="COUNTER", receipt_no="R-1")
    legacy = forms.mark_legacy_paid(actor=admin, type="NEW", basic=BASIC, remark="Receipt book 9")
    entities = ["workflow.application", "workflow.application_basic", "workflow.form_purchase"]
    kinds = set(AuditLog.objects.filter(entity__in=entities).values_list("entity", flat=True))
    assert kinds == set(entities)
    assert AuditLog.objects.filter(entity="workflow.form_purchase").count() == 2
    assert legacy.application_no


# ================================================================== W5.3


def test_form_one_prints_the_entered_vehicle_when_none_was_created(world, object_store):
    app = counter_app(world)
    chassis, motor = app.vehicle.chassis_no, app.vehicle.motor_no
    from apps.workflow.models import Application

    Application.objects.filter(pk=app.pk).update(vehicle=None)  # a duplicate chassis: not created
    app.refresh_from_db()
    ctx = form1.build_context(app)
    assert ctx["chassis_no"] == chassis and ctx["motor_no"] == motor
    assert ctx["capacity_bn"] and ctx["model_name"]


def test_the_bangla_rule_covers_the_other_doors():
    from apps.citizen.serializers import BasicDetailsSerializer as CitizenBasic
    from apps.geo.serializers import GarageWriteSerializer
    from apps.person.serializers import PersonUpdateSerializer
    from apps.workflow.serializers import BasicDetailsSerializer as StaffBasic

    for field in ("present_address", "permanent_address", "education_other"):
        bad = PersonUpdateSerializer(data={field: "House 12, Dhanmondi"}, partial=True)
        assert not bad.is_valid() and bad.errors[field][0].code == "bangla_only", field
    garage = {"name_bn": "Green Garage", "name_en": "G", "lon": 90.4, "lat": 23.7}
    bad_name = GarageWriteSerializer(data=garage)
    assert not bad_name.is_valid() and "name_bn" in bad_name.errors
    bad_address = GarageWriteSerializer(data={**garage, "name_bn": "গ্যারেজ", "address_bn": "Road 3"})
    assert not bad_address.is_valid() and "address_bn" in bad_address.errors
    for cls in (CitizenBasic, StaffBasic):
        assert not cls(data={"name_bn": "Rahim", "mobile": "01712344521"}).is_valid()
    with pytest.raises(BusinessRuleError) as e:
        forms.clean_basic({"name_bn": "Rahim", "mobile": "01712344521"})
    assert e.value.code == "BANGLA_ONLY"
    assert language.violates("Rahim")


def test_a_replaced_document_gets_the_same_picture_checks(
    world, person, object_store, legacy_chain
):
    from apps.workflow.tests.test_engine import open_task, submitted, verify_docs

    r, i = person("verification_officer"), person("police_inspector")
    app = submitted(world)
    verify_docs(app)
    approvals.approve(actor=r, task=open_task(app))
    approvals.return_for_correction(
        actor=i, task=open_task(app, "police_inspector"), reason="Photos are blurred"
    )
    tiny = stored(object_store, png(80, 60), "image/png", "tiny")
    with pytest.raises(BusinessRuleError) as e:
        approvals.add_document(
            actor=world.actor, application=app, doc_type="PHOTO", file_id=tiny.pk
        )
    assert e.value.code == "DOCUMENT_TOO_SMALL"
    pdf_photo = f.app_file()
    with pytest.raises(BusinessRuleError) as e:
        approvals.add_document(
            actor=world.actor, application=app, doc_type="OTHER", subtype="SIGNATURE",
            file_id=pdf_photo.pk,
        )  # fmt: skip
    assert e.value.code == "DOCUMENT_NOT_IMAGE"
    blurry = stored(object_store, png(800, 600, sharp=False), "image/png", "blurry")
    row = approvals.add_document(
        actor=world.actor, application=app, doc_type="PHOTO", file_id=blurry.pk
    )
    app.refresh_from_db()
    assert Flag.DOCUMENT_BLURRY in app.flags
    assert AuditLog.objects.filter(entity="workflow.application_document", entity_id=str(row.pk))


def test_a_new_signature_makes_form_one_again(
    world, person, object_store, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        app = counter_app(world)
    app.refresh_from_db()
    first = app.form1_file_id
    assert first
    from apps.workflow.models import Application

    Application.objects.filter(pk=app.pk).update(state=S.RETURNED)
    sig = stored(object_store, png(400, 120), "image/png", "new-signature")
    with django_capture_on_commit_callbacks(execute=True):
        approvals.add_document(
            actor=world.actor, application=app, doc_type="OTHER", subtype="SIGNATURE",
            file_id=sig.pk,
        )  # fmt: skip
    app.refresh_from_db()
    assert app.form1_file_id and app.form1_file_id != first


def test_webp_pictures_are_checked_like_the_others():
    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (50, 40), "white").save(out, "WEBP")
    assert "image/webp" in upload_quality.IMAGE_MIMES
    quality = upload_quality.measure(out.getvalue())
    assert upload_quality.too_small("nid_copy", quality)


def test_reading_a_picture_never_fails_the_save(world, monkeypatch, object_store):
    from django.core.cache import cache

    def redis_down(*args, **kwargs):
        raise ConnectionError("redis")

    sig = stored(object_store, png(400, 120), "image/png", "cache-down")
    with monkeypatch.context() as m:
        m.setattr(cache, "get", redis_down)
        assert upload_quality.quality_of(sig) is None  # not judged, not a 500
    big = stored(object_store, png(300, 300), "image/png", "big")
    with monkeypatch.context() as m:
        m.setattr(upload_quality, "_MAX_PIXELS", 100)
        assert upload_quality.quality_of(big) is None  # over the pixel limit: not decoded
    assert upload_quality.quality_of(big) is not None


def test_a_cut_signature_is_not_embedded(world, object_store, monkeypatch):
    app = counter_app(world)
    sig = stored(object_store, png(400, 120), "image/png", "cut")
    from apps.workflow.models import ApplicationDocument

    ApplicationDocument.objects.create(
        application=app, doc_type="OTHER", subtype="SIGNATURE", file=sig
    )
    with monkeypatch.context() as m:
        m.setattr(form1, "_MAX_SIGNATURE_BYTES", 10)
        assert form1._signature_data_uri(app) == ""
    assert form1._signature_data_uri(app).startswith("data:image/png;base64,")


class _Answer(SimpleNamespace):
    pass


def test_the_automatic_nid_check_shows_its_result_and_marks_nobody(world, monkeypatch):
    from apps.person import services as person_services

    app = counter_app(world)
    owner = app.applicant_person
    assert owner.has_nid and owner.nid_verify_status == "UNVERIFIED"
    answer = _Answer(
        result="PARTIAL", matched=("name_bn",), checked_at="", provider="mock",
        mismatched=({"field": "father_name", "submitted": "SECRET", "on_record": "VALUE"},),
    )  # fmt: skip
    monkeypatch.setattr(person_services, "_run_check", lambda nid, fields: answer)
    checks.run_nid_check(app.pk)
    row = CheckResult.objects.get(application=app, code="NID_MOCK")
    assert row.status == CheckStatus.WARN and row.detail["mismatched"] == ["father_name"]
    assert "SECRET" not in str(row.detail) and "VALUE" not in str(row.detail)
    owner.refresh_from_db()
    assert owner.nid_verify_status == "UNVERIFIED"  # shown, not marked verified
    good = _Answer(result="VERIFIED", matched=(), mismatched=(), checked_at="", provider="mock")
    monkeypatch.setattr(person_services, "_run_check", lambda nid, fields: good)
    checks.run_nid_check(app.pk)
    assert CheckResult.objects.get(application=app, code="NID_MOCK").status == CheckStatus.PASS
    owner.refresh_from_db()
    assert owner.nid_verify_status == "UNVERIFIED"


def test_the_automatic_nid_check_respects_the_setting_and_a_dead_service(
    world, monkeypatch, person
):
    from apps.core import settings_registry, settings_store
    from apps.person import services as person_services

    app = counter_app(world)
    before = CheckResult.objects.get(application=app, code="NID_MOCK")

    def unreachable(nid, fields):
        raise BusinessRuleError.from_code("NID_SERVICE_UNAVAILABLE")

    monkeypatch.setattr(person_services, "_run_check", unreachable)
    checks.run_nid_check(app.pk)  # a service that cannot be reached leaves the check as it was
    assert CheckResult.objects.get(application=app, code="NID_MOCK").status == before.status
    group = settings_registry.get_def("NID_AUTO_CHECK").group
    settings_store.save_current("NID_AUTO_CHECK", False, group=group, actor=person("police_admin"))
    called: list[int] = []

    def asked(nid, fields):
        called.append(1)

    monkeypatch.setattr(person_services, "_run_check", asked)
    checks.run_nid_check(app.pk)
    assert not called  # switched off: the service is not asked


def test_the_citizen_profile_carries_the_education_text():
    from apps.citizen.serializers import ProfileSerializer

    assert "education_other" in ProfileSerializer().fields
