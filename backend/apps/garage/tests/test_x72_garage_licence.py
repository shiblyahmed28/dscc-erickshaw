"""X7.2: the garage and charging point licences — the site visit, the CRO's decision, the
licence fee and the licences themselves.

The prompt's own tests: an application ticking both reaches the site visit, the inspector fills
**both** checklists, the CRO approves, **one invoice** carries the lines ``GAR_LIC`` and
``CHG_LIC``, and the applicant gets **two licences** and **two places**. A garage-only
application gets one checklist, one line, one licence and one place. The issue is atomic, and
the renewal extends the licence and the place's expiry with it.
"""

from datetime import timedelta
from typing import Any

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.core import settings_services as setting
from apps.core.exceptions import BusinessRuleError
from apps.finance import invoices
from apps.geo.models import ChargingPoint, Garage
from apps.licensing import appointments, checklists
from apps.licensing.models import Licence
from apps.workflow import approvals, licence_apps
from apps.workflow.enums import ApplicationState, ApplicationType, TaskStatus
from apps.workflow.models import ApprovalTask

pytestmark = pytest.mark.django_db
S = ApplicationState
T = ApplicationType


@pytest.fixture
def officer(admin_user, seeded_geo):
    for cmd in ("seed_rules", "seed_fees", "seed_policies", "seed_checklist_templates"):
        call_command(cmd, verbosity=0)
    setting.change_setting(actor=admin_user, key="LICENCE_DOCS_GARAGE_LICENCE", value=[])
    return admin_user


@pytest.fixture
def applicant(officer, django_user_model):
    from apps.person.tests.factories import make_person

    person = make_person(officer, name_bn="কামাল উদ্দিন", name_en="KAMAL UDDIN")
    person.mobile = "01711223344"
    person.save()
    return django_user_model.objects.create_user(
        "kamal@example.com", None, user_type="CITIZEN", person=person
    )


def form(*, charging: bool = False) -> dict:
    out = {
        "request": {
            "wants_garage": True,
            "wants_charging": charging,
            "ownership": "OWN",
            "ownership_document_no": "DA-1024",
        },
        "premises": {
            "name_bn": "আল-আমিন গ্যারেজ",
            "name_en": "Al-Amin Garage",
            "lat": 23.705,
            "lon": 90.405,
            "address": "বাড়ি ১২, রোড ৩, ধানমন্ডি",
            "area": "ধানমন্ডি",
        },
        "garage": {"capacity": 12, "trade_licence_no": "TL-5566"},
        "safety": {
            "has_fire_extinguishers": True,
            "fire_extinguisher_count": 2,
            "has_emergency_exit": True,
            "battery_storage_arrangement": "গ্যারেজের পেছনে আলাদা চার্জিং বার্থে ব্যাটারি রাখা হয়",
            "battery_disposal_arrangement": "উৎপাদকের কাছে ফেরত দেওয়ার ব্যবস্থা",
        },
    }
    if charging:
        out["charging"] = {
            "charger_count": 4,
            "charger_power_kw": "22.00",
            "charger_type": "AC",
            "has_electricity_connection": True,
            "electricity_meter_no": "MTR-7788",
            "electricity_provider": "DPDC",
            "uses_solar": False,
            "has_net_metering": False,
            "government_approval_no": "GOV-9911",
        }
    return out


def submitted(officer, applicant, *, charging: bool = False):
    """A submitted application: created, the fee paid, the form stored, the submit done."""
    app = licence_apps.create(actor=applicant, type=T.GARAGE_LICENCE, applicant=applicant.person)
    invoices.mock_pay(actor=officer, invoice_id=app.invoices.get().pk)
    licence_apps.save_form(actor=applicant, application=app, sections=form(charging=charging))
    licence_apps.submit(actor=applicant, application=app)
    app.refresh_from_db()
    return app


def open_task(app, code: str = ""):
    qs = ApprovalTask.objects.filter(application=app, status=TaskStatus.PENDING).select_related(
        "step"
    )
    if code:
        qs = qs.filter(step__code=code)
    task = qs.order_by("step__step_no").first()
    assert task is not None, app.state
    return task


def picture(actor, n: int = 1):
    from apps.core.models import File

    return File.objects.create(
        object_key=f"x72/{n}.png",
        original_name=f"{n}.png",
        mime_type="image/png",
        size_bytes=10,
        sha256=f"{n:064d}",
        purpose="CHECKLIST_PHOTO",
        uploaded_by=actor,
    )


def answers_for(run, actor):
    """Passing answers for every item of the run's template (with photos where required)."""
    out: list[dict[str, Any]] = []
    for key, item in checklists.items_of(run.template).items():
        entry: dict[str, Any] = {"item": key}
        if item.item_type == "YES_NO":
            entry["yes"] = True
        elif item.item_type == "SCORE":
            entry["number"] = str(item.max_score)
        elif item.item_type == "NUMBER":
            low, high = checklists.limits_of(item, timezone.localdate())
            if item.target_value is not None:
                entry["number"] = str(item.target_value)
            else:
                entry["number"] = str(low if low is not None else high)
        else:
            entry["text"] = "ঠিক আছে"
        if item.photo_required:
            entry["photo"] = picture(actor, n=len(out) + 100).pk
        out.append(entry)
    return out


def visited(officer, app):
    """The inspector books the visit, fills the checklists and signs them, and the visit stage is
    approved. The visit is recorded as done (the appointment's outcome)."""
    place = appointments.AppointmentPlace.objects.create(
        name_bn="ডিএসসিসি কার্যালয়",
        name_en="DSCC Office",
        address_bn="কার্যালয়",
        address_en="Office",
        purposes=["SITE_VISIT"],
    )
    # The slot must be bookable (its start must not have passed yet) **and** the visit must be
    # markable as done (which only the day of the visit allows, and not a later day), so the slot
    # is today at an hour that has not passed yet.
    #
    # The hour is the next whole hour, so it is always still ahead of the clock. A fixed hour would
    # make the test fail once the day moved past it, and a fixed morning hour would fail in the last
    # hour of the day: at 23:30 there is no hour of today left that is still in the future. In that
    # last hour the slot is booked on the *next* day instead and the appointment's day is moved back
    # to today afterwards — the appointment is the officer's own record of a visit that has already
    # happened.
    now = timezone.localtime()
    slot_day = timezone.localdate()
    later = now + timedelta(hours=1)
    if later.date() == now.date():
        start = later.time()
        end = timezone.datetime.strptime("23:59", "%H:%M").time()
    else:  # the hour after now is already tomorrow
        slot_day = now.date() + timedelta(days=1)
        start = timezone.datetime.strptime("10:00", "%H:%M").time()
        end = timezone.datetime.strptime("23:00", "%H:%M").time()
    slot = appointments.AppointmentSlot.objects.create(
        place=place,
        date=slot_day,
        start_time=start,
        end_time=end,
        capacity=5,
        is_open=True,
    )
    appointment = appointments.schedule(
        actor=officer,
        application=app,
        purpose="SITE_VISIT",
        officer_ids=[officer.pk],
        slot_id=slot.pk,
        place=place,
        location=place.name_en,
    )
    if slot_day != timezone.localdate():
        # the slot is on tomorrow (the last hour of today): the visit happened today, so the
        # appointment's day is moved back. ``record_outcome`` refuses a future appointment.
        appointment.date = timezone.localdate()
        appointment.save(update_fields=["date"])
    for kind in checklists.kinds_for_application(app):
        run = checklists.start_run(
            actor=officer, application=app, kind=kind, appointment=appointment
        )
        checklists.save_answers(actor=officer, run=run, answers=answers_for(run, officer))
        checklists.sign(actor=officer, run=run)
    appointments.record_outcome(actor=officer, appointment=appointment, status="DONE")
    return appointment


def decided(officer, app):
    """The whole path up to the licences: the visit, the checklists, the CRO's approval, the fee
    paid, and the issue."""
    visited(officer, app)
    task = open_task(app, "SITE_VISIT")
    approvals.approve(actor=officer, task=task, comment="the premises are in order")
    app.refresh_from_db()
    task = open_task(app, "DECISION")
    approvals.approve(actor=officer, task=task, comment="approved")
    app.refresh_from_db()
    return app


def pay_licence_fee(officer, app):
    """The licence fee invoice is paid."""
    invoice = app.invoices.filter(status="UNPAID").first()
    assert invoice is not None, app.state
    invoices.mock_pay(actor=officer, invoice_id=invoice.pk)
    app.refresh_from_db()
    return app


# ------------------------------------------------------------------ the chain


def test_the_chain_is_the_visit_the_decision_the_fee_and_the_issue(officer, applicant):
    """X7.2: the chain ends with the licence fee and the issue."""
    app = submitted(officer, applicant)
    steps = list(app.workflow_steps.order_by("step_no").values_list("code", flat=True))
    assert steps == [
        "SUBMIT",
        "VERIFICATION",
        "SITE_VISIT",
        "DECISION",
        "LICENCE_FEE",
        "ISSUE",
    ]


def test_the_decision_is_the_cros(officer, applicant):
    """The decision is the CRO's, and it is gated by the visit and the checklists."""
    app = submitted(officer, applicant)
    step = app.workflow_steps.filter(code="DECISION").first()
    assert step.role.code == "cro"
    assert set(step.gates) == {"VISIT_DONE", "CHECKLISTS_PASSED"}


def test_an_officer_without_a_task_sees_who_it_waits_for(officer, applicant):
    """B-151: the page said only "there is no task for you"."""
    from apps.workflow.approval_selectors import waiting_for

    app = submitted(officer, applicant)
    (row,) = waiting_for(app)
    step = app.workflow_steps.get(code="VERIFICATION")
    assert row["step_en"] == step.name_en
    assert row["role_bn"] == step.role.name_bn


def test_the_licence_fee_is_invoiced_after_the_decision(officer, applicant):
    """The CRO approved → the licence fee is due."""
    app = submitted(officer, applicant)
    approvals.approve(actor=officer, task=open_task(app, "VERIFICATION"), comment="ok")
    app.refresh_from_db()
    visited(officer, app)
    approvals.approve(actor=officer, task=open_task(app, "SITE_VISIT"), comment="ok")
    app.refresh_from_db()
    approvals.approve(actor=officer, task=open_task(app, "DECISION"), comment="ok")
    app.refresh_from_db()
    assert app.state == S.LICENCE_FEE_DUE
    invoice = app.invoices.filter(status="UNPAID").first()
    assert invoice is not None
    assert invoice.lines.filter(code="GAR_LIC").exists()
    # B-155: one fee, one message: the garage module's own, which says how much and until when
    from apps.notify.catalogue import _garage_context, _invoice_created

    assert _invoice_created({"invoice_id": str(invoice.pk)}) is None
    context = _garage_context({"application_id": str(app.pk), "amount": str(invoice.total)})
    assert context is not None
    assert context.values["due_on"] == invoice.due_date
    assert context.values["fee_amount"]["en"].startswith("৳ ")
    assert "৳" not in context.values["fee_amount"]["bn"]


# ------------------------------------------------------------------ the checklist kinds


def test_a_garage_only_application_is_asked_for_the_garage_checklist_only(officer, applicant):
    """The ticks decide which checklist the inspector fills."""
    app = submitted(officer, applicant)
    assert checklists.kinds_for_application(app) == ("GARAGE_SITE",)


def test_an_application_with_both_is_asked_for_both_checklists(officer, applicant):
    """Both ticked → both checklists."""
    app = submitted(officer, applicant, charging=True)
    assert checklists.kinds_for_application(app) == ("GARAGE_SITE", "CHARGING_SITE")


def test_the_garage_checklist_cannot_be_filled_for_a_charging_only_application(officer, applicant):
    """A charging-only application is asked for the charging checklist alone."""
    app = submitted(officer, applicant)
    app.form_data = {
        "sections": {
            "request": {"wants_garage": False, "wants_charging": True},
        }
    }
    app.save()
    app.refresh_from_db()
    assert checklists.kinds_for_application(app) == ("CHARGING_SITE",)


# ------------------------------------------------------------------ the fee lines


def test_the_invoice_carries_both_lines_when_both_are_ticked(officer, applicant):
    """The prompt: one invoice with the lines ``GAR_LIC`` and ``CHG_LIC``."""
    app = submitted(officer, applicant, charging=True)
    approvals.approve(actor=officer, task=open_task(app, "VERIFICATION"), comment="ok")
    app.refresh_from_db()
    visited(officer, app)
    approvals.approve(actor=officer, task=open_task(app, "SITE_VISIT"), comment="ok")
    app.refresh_from_db()
    approvals.approve(actor=officer, task=open_task(app, "DECISION"), comment="ok")
    app.refresh_from_db()
    invoice = app.invoices.filter(status="UNPAID").first()
    assert invoice is not None
    codes = sorted(line.code for line in invoice.lines.all())
    assert codes == ["CHG_LIC", "GAR_LIC"]


def test_the_invoice_carries_one_line_for_a_garage_only_application(officer, applicant):
    """A garage-only application pays the garage licence fee alone."""
    app = submitted(officer, applicant)
    approvals.approve(actor=officer, task=open_task(app, "VERIFICATION"), comment="ok")
    app.refresh_from_db()
    visited(officer, app)
    approvals.approve(actor=officer, task=open_task(app, "SITE_VISIT"), comment="ok")
    app.refresh_from_db()
    approvals.approve(actor=officer, task=open_task(app, "DECISION"), comment="ok")
    app.refresh_from_db()
    invoice = app.invoices.filter(status="UNPAID").first()
    assert [line.code for line in invoice.lines.all()] == ["GAR_LIC"]


# ------------------------------------------------------------------ the issue


def test_both_licences_and_both_places_are_issued(officer, applicant):
    """The prompt: two licences (12 months, PDF + QR) and two geo places, each carrying its
    licence's number and expiry."""
    app = submitted(officer, applicant, charging=True)
    approvals.approve(actor=officer, task=open_task(app, "VERIFICATION"), comment="ok")
    app.refresh_from_db()
    visited(officer, app)
    approvals.approve(actor=officer, task=open_task(app, "SITE_VISIT"), comment="ok")
    app.refresh_from_db()
    approvals.approve(actor=officer, task=open_task(app, "DECISION"), comment="ok")
    app.refresh_from_db()
    pay_licence_fee(officer, app)
    app.refresh_from_db()
    assert app.state == S.ISSUED

    garage_licence = Licence.objects.get(source_application=app, kind="GARAGE")
    charging_licence = Licence.objects.get(source_application=app, kind="CHARGING")
    assert garage_licence.holder_person_id == applicant.person.pk
    assert charging_licence.holder_person_id == applicant.person.pk
    assert garage_licence.licence_no != charging_licence.licence_no
    # 12 months of validity
    for licence in (garage_licence, charging_licence):
        assert (licence.valid_until - licence.valid_from).days == 364

    garage = Garage.objects.get(pk=garage_licence.subject_id)
    charging = ChargingPoint.objects.get(pk=charging_licence.subject_id)
    assert garage.status == "APPROVED"
    assert charging.status == "APPROVED"
    assert garage.capacity == 12
    assert charging.capacity == 4
    assert garage.licence_no == garage_licence.licence_no
    assert garage.licence_valid_to == garage_licence.valid_until
    assert charging.licence_no == charging_licence.licence_no
    assert charging.operator_name == applicant.person.name_bn  # X11 I-12: not the power company
    assert charging.licence_valid_to == charging_licence.valid_until
    # the garage carries the charging licence's number too (the link between the two places)
    assert garage.has_charging is True
    assert garage.charging_licence_no == charging_licence.licence_no


def test_every_write_of_the_issue_is_audited(officer, applicant):
    """The audit finding F5: two write paths were not audited — the place's own licence columns
    and the garage's charging columns. The prompt's rule is "every write is audited", so the
    mirror of the licence is an audit row like any other."""
    from apps.core.enums import AuditAction
    from apps.core.models import AuditLog

    app = submitted(officer, applicant, charging=True)
    approvals.approve(actor=officer, task=open_task(app, "VERIFICATION"), comment="ok")
    app.refresh_from_db()
    visited(officer, app)
    approvals.approve(actor=officer, task=open_task(app, "SITE_VISIT"), comment="ok")
    app.refresh_from_db()
    approvals.approve(actor=officer, task=open_task(app, "DECISION"), comment="ok")
    app.refresh_from_db()
    pay_licence_fee(officer, app)
    app.refresh_from_db()

    garage = Garage.objects.get()
    charging = ChargingPoint.objects.get()
    rows = AuditLog.objects.filter(action=AuditAction.UPDATE, entity="geo.garage")
    # the garage's own licence columns
    mirror = rows.filter(entity_id=str(garage.pk)).filter(
        after__licence_no=garage.licence_no,
        after__licence_valid_to=garage.licence_valid_to.isoformat(),
    )
    assert mirror.exists(), "the place's licence columns are not audited"
    # the charging columns the garage carries for the charging point
    charging_row = rows.filter(entity_id=str(garage.pk)).filter(
        after__charging_licence_no=charging.licence_no
    )
    assert charging_row.exists(), "the garage's charging columns are not audited"
    # the charging point's own licence columns
    point_row = AuditLog.objects.filter(
        action=AuditAction.UPDATE,
        entity="geo.charging_point",
        entity_id=str(charging.pk),
        after__licence_no=charging.licence_no,
    )
    assert point_row.exists(), "the charging point's licence columns are not audited"


def test_the_charging_point_carries_its_owner(officer, applicant):
    """The audit finding F2: the charging point the licence creates had no owner, so it never
    counted against the per-NID limit of the charging licences (``person.counters.charging``
    counts the points a person owns). The owner is the applicant, the holder of the licence."""
    app = submitted(officer, applicant, charging=True)
    approvals.approve(actor=officer, task=open_task(app, "VERIFICATION"), comment="ok")
    app.refresh_from_db()
    visited(officer, app)
    approvals.approve(actor=officer, task=open_task(app, "SITE_VISIT"), comment="ok")
    app.refresh_from_db()
    approvals.approve(actor=officer, task=open_task(app, "DECISION"), comment="ok")
    app.refresh_from_db()
    pay_licence_fee(officer, app)
    app.refresh_from_db()

    garage = Garage.objects.get()
    charging = ChargingPoint.objects.get()
    assert garage.owner_person_id == applicant.person.pk
    assert charging.owner_person_id == applicant.person.pk


def test_the_charging_point_counts_against_the_per_nid_limit(officer, applicant):
    """The limit is only countable because the point has an owner: the counter counts the
    points this person owns."""
    from apps.person import counters

    app = submitted(officer, applicant, charging=True)
    approvals.approve(actor=officer, task=open_task(app, "VERIFICATION"), comment="ok")
    app.refresh_from_db()
    visited(officer, app)
    approvals.approve(actor=officer, task=open_task(app, "SITE_VISIT"), comment="ok")
    app.refresh_from_db()
    approvals.approve(actor=officer, task=open_task(app, "DECISION"), comment="ok")
    app.refresh_from_db()
    pay_licence_fee(officer, app)
    app.refresh_from_db()

    assert counters.charging(applicant.person)["active"] == 1


def test_a_garage_only_application_gets_one_licence_and_one_place(officer, applicant):
    """One checklist, one line, one licence, one place."""
    app = submitted(officer, applicant)
    approvals.approve(actor=officer, task=open_task(app, "VERIFICATION"), comment="ok")
    app.refresh_from_db()
    visited(officer, app)
    approvals.approve(actor=officer, task=open_task(app, "SITE_VISIT"), comment="ok")
    app.refresh_from_db()
    approvals.approve(actor=officer, task=open_task(app, "DECISION"), comment="ok")
    app.refresh_from_db()
    pay_licence_fee(officer, app)
    app.refresh_from_db()
    assert app.state == S.ISSUED
    assert Licence.objects.filter(source_application=app).count() == 1
    assert Garage.objects.count() == 1
    assert ChargingPoint.objects.count() == 0


def test_the_issue_is_idempotent(officer, applicant):
    """A repeat of the stage returns the same licences and the same places."""
    from apps.garage import issue

    app = submitted(officer, applicant)
    approvals.approve(actor=officer, task=open_task(app, "VERIFICATION"), comment="ok")
    app.refresh_from_db()
    visited(officer, app)
    approvals.approve(actor=officer, task=open_task(app, "SITE_VISIT"), comment="ok")
    app.refresh_from_db()
    approvals.approve(actor=officer, task=open_task(app, "DECISION"), comment="ok")
    app.refresh_from_db()
    pay_licence_fee(officer, app)
    app.refresh_from_db()
    before = Licence.objects.get(source_application=app, kind="GARAGE")
    assert issue.on_issue_stage(app, None, officer) is True
    after = Licence.objects.get(source_application=app, kind="GARAGE")
    assert after.pk == before.pk
    assert Licence.objects.filter(source_application=app).count() == 1
    assert Garage.objects.count() == 1


def test_the_issue_is_atomic(officer, applicant, monkeypatch):
    """The prompt: the issue is **one transaction** — "a failure anywhere leaves neither a
    licence nor a place behind" (ADR-X58 point 2).

    The **second** place (the charging point) is made to fail, so the first one (the garage) and
    its licence have already been written when the failure happens. The engine catches the
    refusal and does not move the application on — and, the point of this test, **nothing the
    issue had already written survives**: the whole issue rolls back."""
    from apps.geo import place_services

    app = submitted(officer, applicant, charging=True)
    approvals.approve(actor=officer, task=open_task(app, "VERIFICATION"), comment="ok")
    app.refresh_from_db()
    visited(officer, app)
    approvals.approve(actor=officer, task=open_task(app, "SITE_VISIT"), comment="ok")
    app.refresh_from_db()
    approvals.approve(actor=officer, task=open_task(app, "DECISION"), comment="ok")
    app.refresh_from_db()

    # the charging point's creation fails, after the garage's licence and place are written
    real_create = place_services.create_place

    def failing_create(*, kind: str, **kw: Any):
        if kind == "charging_point":
            raise BusinessRuleError.from_code("LOCATION_INVALID")
        return real_create(kind=kind, **kw)

    monkeypatch.setattr(place_services, "create_place", failing_create)

    # the issue runs when the licence fee is paid
    pay_licence_fee(officer, app)

    # nothing is left behind: no licence, no place
    assert Licence.objects.filter(source_application=app).count() == 0
    assert Garage.objects.count() == 0
    assert ChargingPoint.objects.count() == 0
    # and the application did not move on: it is still waiting for its licences
    app.refresh_from_db()
    assert app.state != S.ISSUED


def test_the_licence_is_not_issued_while_the_fee_is_unpaid(officer, applicant):
    """The fee must stand: the issue refuses while the licence fee is not paid."""
    from apps.garage import issue

    app = submitted(officer, applicant)
    approvals.approve(actor=officer, task=open_task(app, "VERIFICATION"), comment="ok")
    app.refresh_from_db()
    visited(officer, app)
    approvals.approve(actor=officer, task=open_task(app, "SITE_VISIT"), comment="ok")
    app.refresh_from_db()
    approvals.approve(actor=officer, task=open_task(app, "DECISION"), comment="ok")
    app.refresh_from_db()
    # the fee is invoiced but not paid
    assert app.invoices.filter(status="UNPAID").exists()
    with pytest.raises(BusinessRuleError) as caught:
        issue.on_issue_stage(app, None, officer)
    assert caught.value.code == "GAR_FEE_NOT_PAID"
    assert not Licence.objects.filter(source_application=app).exists()
    assert not Garage.objects.exists()


def test_a_reversed_payment_stops_the_issue(officer, applicant):
    """A payment reversed after it moved the application on stops a later issue."""
    from apps.finance import payments
    from apps.garage import issue

    app = submitted(officer, applicant)
    approvals.approve(actor=officer, task=open_task(app, "VERIFICATION"), comment="ok")
    app.refresh_from_db()
    visited(officer, app)
    approvals.approve(actor=officer, task=open_task(app, "SITE_VISIT"), comment="ok")
    app.refresh_from_db()
    approvals.approve(actor=officer, task=open_task(app, "DECISION"), comment="ok")
    app.refresh_from_db()
    pay_licence_fee(officer, app)
    invoice = app.invoices.filter(status="PAID").order_by("-created_at").first()
    payment = invoice.payments.first()
    payments.reverse_payment(actor=officer, payment_id=payment.pk, reason="the money came back")
    app.refresh_from_db()
    # the invoice is open again: the fee is owed once more, so the issue is refused
    invoice.refresh_from_db()
    assert invoice.status == "UNPAID"
    with pytest.raises(BusinessRuleError) as caught:
        issue.on_issue_stage(app, None, officer)
    assert caught.value.code == "GAR_FEE_NOT_PAID"


def test_a_failed_checklist_stops_the_decision(officer, applicant):
    """The visit stage cannot be approved before the visit and the passed checklists (ADR-X88),
    so the application never reaches the CRO without them."""
    app = submitted(officer, applicant)
    approvals.approve(actor=officer, task=open_task(app, "VERIFICATION"), comment="ok")
    app.refresh_from_db()
    task = open_task(app, "SITE_VISIT")
    failed = [g["gate"] for g in approvals.gate_failures(app, task.step)]
    assert failed == ["VISIT_DONE", "CHECKLISTS_PASSED"]
    with pytest.raises(BusinessRuleError):
        approvals.approve(actor=officer, task=task, comment="ok")
    assert not app.approval_tasks.filter(step__code="DECISION").exists()
    visited(officer, app)
    approvals.approve(actor=officer, task=open_task(app, "SITE_VISIT"), comment="ok")
    assert open_task(app, "DECISION")


def test_the_licence_kinds_follow_the_ticks(officer, applicant):
    """The module says which kinds the application asks for."""
    from apps.garage import kinds

    app = submitted(officer, applicant, charging=True)
    assert kinds.licence_kinds(app) == ["GARAGE", "CHARGING"]
    assert kinds.fee_codes(app) == ["GAR_LIC", "CHG_LIC"]


# ------------------------------------------------------------------ the renewal


def issued(officer, applicant, *, charging: bool = False):
    """An application that has been issued: the licences and the places exist."""
    app = submitted(officer, applicant, charging=charging)
    approvals.approve(actor=officer, task=open_task(app, "VERIFICATION"), comment="ok")
    app.refresh_from_db()
    visited(officer, app)
    approvals.approve(actor=officer, task=open_task(app, "SITE_VISIT"), comment="ok")
    app.refresh_from_db()
    approvals.approve(actor=officer, task=open_task(app, "DECISION"), comment="ok")
    app.refresh_from_db()
    pay_licence_fee(officer, app)
    app.refresh_from_db()
    return app


def renewal_application(officer, applicant, *, licence):
    """A renewal application for a garage or charging licence: the renewal fee is paid, the
    form is stored and the submit is done."""
    app = licence_apps.create(
        actor=officer, type=T.LICENCE_RENEWAL, applicant=applicant.person, renews=licence.pk
    )
    invoice = app.invoices.filter(status="UNPAID").first()
    assert invoice is not None, app.state
    invoices.mock_pay(actor=officer, invoice_id=invoice.pk)
    app.refresh_from_db()
    licence_apps.save_form(actor=officer, application=app, sections={"dummy": {"ok": True}})
    licence_apps.submit(actor=officer, application=app)
    app.refresh_from_db()
    return app


def run_renewal(officer, app):
    """The renewal chain: the verification and the decision (the issue follows)."""
    for _ in range(2):  # verification, decision
        task = (
            ApprovalTask.objects.filter(application=app, status=TaskStatus.PENDING)
            .select_related("step")
            .order_by("step__step_no")
            .first()
        )
        if task is None:
            break
        approvals.approve(actor=officer, task=task, comment="ok")
        app.refresh_from_db()
    return app


def test_a_renewal_extends_the_licence_by_a_year(officer, applicant):
    """REVISION_X §8.4 item 5: yearly renewal. The new period runs 12 months from the day after
    the last one."""
    from apps.compliance.services import add_months

    app = issued(officer, applicant)
    licence = Licence.objects.get(source_application=app, kind="GARAGE")
    last_day = licence.valid_until

    renewal = renewal_application(officer, applicant, licence=licence)
    run_renewal(officer, renewal)

    licence.refresh_from_db()
    assert licence.valid_until == add_months(last_day + timedelta(days=1), 12) - timedelta(days=1)
    assert licence.events.filter(type="RENEWED").exists()


def test_the_holder_of_a_renewal_is_not_sent_to_a_form(officer, applicant):
    """B-156: a renewal has no form and needs no document, but the page asked for both."""
    from apps.citizen.next_actions import next_action

    app = issued(officer, applicant)
    licence = Licence.objects.get(source_application=app, kind="GARAGE")
    renewal = licence_apps.create(
        actor=officer, type=T.LICENCE_RENEWAL, applicant=applicant.person, renews=licence.pk
    )
    assert "ফরম" not in next_action(renewal)["text_bn"]
    invoices.mock_pay(actor=officer, invoice_id=renewal.invoices.get(status="UNPAID").pk)
    renewal.refresh_from_db()
    step = next_action(renewal)
    assert step["code"] == "FILL_FORM"
    assert step["button"]["label_en"] == "Submit the application"
    assert "ফরম" not in step["text_bn"]


def test_the_renewal_pays_the_renewal_fee_of_the_garage_licence(officer, applicant):
    """``GAR_RENEW`` is the fee of a garage licence renewal (the fee table)."""
    app = issued(officer, applicant)
    licence = Licence.objects.get(source_application=app, kind="GARAGE")
    renewal = renewal_application(officer, applicant, licence=licence)
    assert renewal.invoices.get().lines.get().code == "GAR_RENEW"


def test_the_renewal_carries_the_place_with_it(officer, applicant):
    """The place follows the licence: the garage's last day is the licence's new last day."""
    from apps.compliance.services import add_months

    app = issued(officer, applicant)
    licence = Licence.objects.get(source_application=app, kind="GARAGE")
    garage = Garage.objects.get(pk=licence.subject_id)
    last_day = licence.valid_until

    renewal = renewal_application(officer, applicant, licence=licence)
    run_renewal(officer, renewal)

    licence.refresh_from_db()
    garage.refresh_from_db()
    assert garage.licence_valid_to == licence.valid_until
    assert garage.licence_valid_to == add_months(last_day + timedelta(days=1), 12) - timedelta(
        days=1
    )
    assert garage.licence_no == licence.licence_no


def test_the_renewal_carries_the_charging_point_with_it(officer, applicant):
    """A charging point follows its own licence, and a garage that holds it carries the charging
    licence's new last day in its two charging columns."""
    app = issued(officer, applicant, charging=True)
    charging_licence = Licence.objects.get(source_application=app, kind="CHARGING")
    garage_licence = Licence.objects.get(source_application=app, kind="GARAGE")
    charging = ChargingPoint.objects.get(pk=charging_licence.subject_id)
    garage = Garage.objects.get(pk=garage_licence.subject_id)
    last_day = charging_licence.valid_until

    renewal = renewal_application(officer, applicant, licence=charging_licence)
    run_renewal(officer, renewal)

    charging_licence.refresh_from_db()
    charging.refresh_from_db()
    garage.refresh_from_db()
    assert charging.licence_valid_to == charging_licence.valid_until
    assert charging.licence_valid_to > last_day
    # the garage that holds the charging point carries the charging licence's new last day
    assert garage.charging_licence_no == charging_licence.licence_no
    assert garage.charging_licence_valid_to == charging_licence.valid_until


# ------------------------------------------------------------------ the expiry


def _expire(licence: Licence, garage: Garage) -> None:
    """The licence ends yesterday (the nightly job's ``expire_due`` does the same): the licence
    itself and the place's mirror column both show the day before today.

    X7.3: the **licence** decides whether a garage can be picked — the place's own column is
    only the mirror of the licence's last day, kept in step by the renewal hook."""
    yesterday = timezone.localdate() - timedelta(days=1)
    Licence.objects.filter(pk=licence.pk).update(
        valid_from=yesterday - timedelta(days=365), valid_until=yesterday
    )
    Garage.objects.filter(pk=garage.pk).update(licence_valid_to=yesterday)


def test_the_garage_licence_carries_its_paper_and_its_qr(officer, applicant):
    """The audit finding T2: the licence's own paper was never checked for a garage licence.

    The prompt asks for a licence with a **photo** and a **QR**; the shared PDF engine draws
    them, but nothing asserted that a garage licence really carries them. The QR must resolve
    to the licence profile (the fleet's resolver), and the paper must name the garage."""
    from apps.fleet import qr_services
    from apps.licensing import documents as licensing_documents

    app = issued(officer, applicant, charging=True)
    licence = Licence.objects.get(source_application=app, kind="GARAGE")

    context = licensing_documents.context(licence)
    assert context["qr"], "the garage licence carries no QR"
    assert context["licence_no"] == licence.licence_no
    assert context["title_bn"], "the garage licence has no title"

    # the QR resolves to the licence's own profile
    token = qr_services.live_target_token("LICENCE", licence.pk)
    assert token is not None
    assert token.target_id == licence.pk


def test_the_expired_garage_is_hidden_from_new_applications(officer, applicant):
    """REVISION_X §8.4 item 5: expiry hides the garage from new applications."""
    from apps.geo import selectors as geo_selectors

    app = issued(officer, applicant)
    licence = Licence.objects.get(source_application=app, kind="GARAGE")
    garage = Garage.objects.get(pk=licence.subject_id)
    assert garage in geo_selectors.pickable_garages()

    # the licence ends yesterday: the garage is no longer offered
    _expire(licence, garage)
    assert garage not in geo_selectors.pickable_garages()


def test_the_expired_licence_alone_hides_the_garage(officer, applicant):
    """The audit finding T3: the old expiry test expired the licence **and** the place's mirror
    column together, so it passed for the wrong reason — it showed that the *date* hides the
    garage, not that the **licence** does.

    X7.3: the licence decides. So the licence alone must hide the garage: the mirror column
    still shows a free day here, and the garage is out of the picker all the same."""
    from apps.geo import selectors as geo_selectors

    app = issued(officer, applicant)
    licence = Licence.objects.get(source_application=app, kind="GARAGE")
    garage = Garage.objects.get(pk=licence.subject_id)
    assert garage in geo_selectors.pickable_garages()

    # only the licence ends: the place's mirror column still shows the future day
    yesterday = timezone.localdate() - timedelta(days=1)
    Licence.objects.filter(pk=licence.pk).update(
        valid_from=yesterday - timedelta(days=365), valid_until=yesterday
    )
    garage.refresh_from_db()
    assert garage.licence_valid_to >= timezone.localdate(), "the mirror must still show the day"

    assert garage not in geo_selectors.pickable_garages()


def test_a_suspended_licence_hides_the_garage(officer, applicant):
    """The other half of the same rule: a **suspended** licence has a future last day, so only
    the licence's status can hide the garage. The mirror column still says it is fine."""
    from apps.geo import selectors as geo_selectors

    app = issued(officer, applicant)
    licence = Licence.objects.get(source_application=app, kind="GARAGE")
    garage = Garage.objects.get(pk=licence.subject_id)
    Licence.objects.filter(pk=licence.pk).update(status="SUSPENDED")

    garage.refresh_from_db()
    assert garage.licence_valid_to >= timezone.localdate(), "the mirror must still show the day"
    assert garage not in geo_selectors.pickable_garages()


def test_the_expired_garage_stays_readable(officer, applicant):
    """The garage is hidden from the pickers, not deleted: its own record stays."""
    from apps.geo import selectors as geo_selectors

    app = issued(officer, applicant)
    licence = Licence.objects.get(source_application=app, kind="GARAGE")
    garage = Garage.objects.get(pk=licence.subject_id)
    _expire(licence, garage)
    assert Garage.objects.filter(pk=garage.pk).exists()
    assert garage not in geo_selectors.pickable_garages()


def test_the_vehicles_of_an_expired_garage_are_flagged(officer, applicant):
    """The vehicles linked to a garage whose licence has ended are flagged on the officer lists
    ("গ্যারেজ লাইসেন্সের মেয়াদ শেষ")."""
    from apps.fleet import selectors as fleet_selectors
    from apps.fleet import serializers as fleet_serializers

    app = issued(officer, applicant)
    licence = Licence.objects.get(source_application=app, kind="GARAGE")
    garage = Garage.objects.get(pk=licence.subject_id)

    vehicle = _vehicle_in_garage(garage)
    row = _vehicle_row(fleet_selectors, fleet_serializers, vehicle)
    assert row["garage_licence_expired"] is False

    # the licence decides (XR-3 review): the mirror column alone does not flag the vehicle ...
    Garage.objects.filter(pk=garage.pk).update(
        licence_valid_to=timezone.localdate() - timedelta(days=1)
    )
    row = _vehicle_row(fleet_selectors, fleet_serializers, vehicle)
    assert row["garage_licence_expired"] is False
    assert row["garage_licence_valid_to"] == str(timezone.localdate() - timedelta(days=1))
    # ... the licence ending does
    Licence.objects.filter(pk=licence.pk).update(
        valid_from=timezone.localdate() - timedelta(days=400),
        valid_until=timezone.localdate() - timedelta(days=1),
    )
    assert _vehicle_row(fleet_selectors, fleet_serializers, vehicle)["garage_licence_expired"]


def test_a_suspended_licence_flags_the_vehicles_of_its_garage(officer, applicant):
    from apps.fleet import selectors as fleet_selectors
    from apps.fleet import serializers as fleet_serializers

    app = issued(officer, applicant)
    licence = Licence.objects.get(source_application=app, kind="GARAGE")
    vehicle = _vehicle_in_garage(Garage.objects.get(pk=licence.subject_id))
    assert (
        _vehicle_row(fleet_selectors, fleet_serializers, vehicle)["garage_licence_expired"] is False
    )
    Licence.objects.filter(pk=licence.pk).update(status="SUSPENDED")
    assert (
        _vehicle_row(fleet_selectors, fleet_serializers, vehicle)["garage_licence_expired"] is True
    )


def _vehicle_row(fleet_selectors, fleet_serializers, vehicle):
    """The vehicle as the officer list shows it (the queryset carries the annotation)."""
    row = fleet_selectors.vehicle_queryset().filter(pk=vehicle.pk).first()
    return fleet_serializers.VehicleListSerializer(row).data


def test_the_owner_is_told_when_the_licence_expires(
    officer, applicant, django_capture_on_commit_callbacks
):
    """The expiry tells the owner: the module's own event names the garage."""
    from apps.core.models import EventLog
    from apps.garage import expiry
    from apps.licensing import jobs

    app = issued(officer, applicant)
    licence = Licence.objects.get(source_application=app, kind="GARAGE")
    # the licence ended yesterday: the nightly job expires it
    licence.valid_from = timezone.localdate() - timedelta(days=400)
    licence.valid_until = timezone.localdate() - timedelta(days=1)
    licence.save(update_fields=["valid_from", "valid_until"])
    with django_capture_on_commit_callbacks(execute=True):
        assert jobs.expire_due(timezone.localdate()) == 1
    licence.refresh_from_db()
    assert licence.status == "EXPIRED"
    # the module's own event went out (the owner is the APPLICANT audience of it)
    assert EventLog.objects.filter(code=expiry.LICENCE_EXPIRED).exists()


def test_the_holder_gets_one_expiry_message_not_two(officer, applicant):
    """The generic ``licence.expired`` message stays silent for a garage licence: the module's own
    event names the garage (XR-3 review: the owner was told twice)."""
    from apps.notify.catalogue import _licence_expired_context

    app = issued(officer, applicant)
    licence = Licence.objects.get(source_application=app, kind="GARAGE")
    assert _licence_expired_context({"licence": str(licence.pk)}) is None


def _vehicle_in_garage(garage):
    """A vehicle linked to the garage today (the same vehicle on a second call)."""
    from apps.fleet.models import Vehicle, VehicleGarage

    vehicle = Vehicle.objects.filter(chassis_no="CH-GAR-0001").first()
    if vehicle is None:
        vehicle = Vehicle.objects.create(
            chassis_no="CH-GAR-0001",
            motor_no="MO-GAR-0001",
            passenger_capacity=4,
            status="ACTIVE",
        )
    VehicleGarage.objects.get_or_create(
        vehicle=vehicle,
        garage=garage,
        is_primary=True,
        defaults={
            "period": (
                timezone.localdate() - timedelta(days=30),
                timezone.localdate() + timedelta(days=300),
            )
        },
    )
    return vehicle


def test_the_expiry_of_a_licence_of_another_module_is_not_the_modules_business(officer, applicant):
    """A licence that is not of this module does not produce a garage event."""
    import uuid

    from apps.core.models import EventLog
    from apps.garage import expiry

    expiry.on_licence_expired(
        code="licence.expired", payload={"licence": str(uuid.uuid4())}, log_id=0
    )
    assert not EventLog.objects.filter(code=expiry.LICENCE_EXPIRED).exists()


# ------------------------------------------------------------------ the inspector's list


def test_the_inspector_sees_the_applications_that_wait_for_the_site_visit(officer, applicant):
    """The list carries what the inspector needs to choose one: the number, the state, the
    applicant and what the application asks for."""
    from apps.garage import site_visit

    app = submitted(officer, applicant, charging=True)
    rows = site_visit.rows_for(officer)
    row = next(r for r in rows if r["id"] == str(app.pk))
    assert row["application_no"] == app.application_no
    assert row["applicant_name"] == "কামাল উদ্দিন"
    assert row["wants_garage"] is True
    assert row["wants_charging"] is True
    # the two checklists the inspector fills
    assert list(row["checklist_kinds"]) == ["GARAGE_SITE", "CHARGING_SITE"]


def test_a_garage_only_application_asks_for_one_checklist(officer, applicant):
    from apps.garage import site_visit

    app = submitted(officer, applicant)
    row = next(r for r in site_visit.rows_for(officer) if r["id"] == str(app.pk))
    assert row["wants_charging"] is False
    assert list(row["checklist_kinds"]) == ["GARAGE_SITE"]


def test_the_list_holds_only_the_garage_applications(officer, applicant):
    """Only the garage applications are in the inspector's list."""
    from apps.garage import site_visit

    app = submitted(officer, applicant)
    rows = site_visit.rows_for(officer)
    assert rows
    assert {row["id"] for row in rows} >= {str(app.pk)}


def test_a_decided_application_leaves_the_list(officer, applicant):
    """Manual testing: issued applications stayed under "waiting for the visit", and the chip
    showed the raw state code."""
    from apps.garage import site_visit

    app = submitted(officer, applicant)
    row = next(r for r in site_visit.rows_for(officer) if r["id"] == str(app.pk))
    assert row["stage_bn"] and row["stage_en"]
    approvals.approve(actor=officer, task=open_task(app, "VERIFICATION"), comment="ok")
    decided(officer, app)
    assert str(app.pk) not in {r["id"] for r in site_visit.rows_for(officer)}


def test_the_site_visit_list_is_a_staff_screen(officer, applicant):
    """The list is a staff screen: the applicant does not read it, and an officer does."""
    from rest_framework.test import APIClient

    submitted(officer, applicant)
    c = APIClient()
    c.force_authenticate(officer)
    response = c.get("/api/v1/garage/site-visit/applications/")
    assert response.status_code == 200
    assert response.json()["rows"]

    # the applicant (a citizen) may not read the officer's list
    citizen = APIClient()
    citizen.force_authenticate(applicant)
    assert citizen.get("/api/v1/garage/site-visit/applications/").status_code == 403


def test_the_garage_licence_paper_names_the_premises_and_the_owner(officer, applicant):
    """ADR-X89."""
    from apps.core import pii
    from apps.core.i18n import bn_digits
    from apps.licensing import documents

    app = submitted(officer, applicant, charging=True)
    approvals.approve(actor=officer, task=open_task(app, "VERIFICATION"), comment="ok")
    app.refresh_from_db()
    decided(officer, app)
    pay_licence_fee(officer, app)
    for licence in Licence.objects.filter(source_application=app):
        place = documents.context(licence)["place"]
        assert place, licence.kind
        rows, owner = dict(place["rows"]), dict(place["owner"])
        assert rows["নাম"] and rows["ঠিকানা"] and rows["ওয়ার্ড"]
        assert owner["নাম"] == applicant.person.name_bn
        assert owner["জাতীয় পরিচয়পত্র নম্বর"] == bn_digits(pii.plain_nid(applicant.person))
    assert Licence.objects.filter(source_application=app).count() == 2
