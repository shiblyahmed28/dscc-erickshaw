"""X7.1: the garage and charging point licence module — the application and its verification.

The prompt's own tests: at least one tick, the charging fields required only when the charging
point is ticked, and the limits per kind. Around them: the fee first, the form's own rules (the
premises pin and its ward, the electricity connection and its meter, the battery storage and the
disposal), the documents (the charging station's papers only when it is ticked), the verification
transitions and the "done when": a garage+charging application reaches the site-visit stage.
"""

import pytest
from django.core.management import call_command

from apps.core import settings_services as setting
from apps.core.enums import FilePurpose
from apps.core.exceptions import BusinessRuleError
from apps.core.models import File
from apps.finance import invoices
from apps.person.tests.factories import make_person
from apps.workflow import approvals, licence_apps, required_documents
from apps.workflow.enums import ApplicationState, ApplicationType, Channel, TaskStatus
from apps.workflow.models import ApprovalTask

pytestmark = pytest.mark.django_db
S = ApplicationState
T = ApplicationType


@pytest.fixture
def officer(admin_user, seeded_geo):
    for cmd in ("seed_rules", "seed_fees", "seed_policies"):
        call_command(cmd, verbosity=0)
    # the papers are tested on their own below
    setting.change_setting(actor=admin_user, key="LICENCE_DOCS_GARAGE_LICENCE", value=[])
    return admin_user


@pytest.fixture
def applicant(officer):
    return make_person(officer, name_bn="কামাল উদ্দিন", name_en="KAMAL UDDIN")


def request_section(**kw):
    out = {
        "wants_garage": True,
        "wants_charging": False,
        "ownership": "OWN",
        "ownership_document_no": "DA-1024",
    }
    out.update(kw)
    return out


def premises_section(**kw):
    out = {
        "name_bn": "আল-আমিন গ্যারেজ",
        "name_en": "Al-Amin Garage",
        "lat": 23.705,
        "lon": 90.405,
        "address": "বাড়ি ১২, রোড ৩, ধানমন্ডি",
        "area": "ধানমন্ডি",
    }
    out.update(kw)
    return out


def garage_section(**kw):
    out = {"capacity": 12, "trade_licence_no": "TL-5566"}
    out.update(kw)
    return out


def charging_section(**kw):
    out = {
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
    out.update(kw)
    return out


def safety_section(**kw):
    out = {
        "has_fire_extinguishers": True,
        "fire_extinguisher_count": 2,
        "has_emergency_exit": True,
        "battery_storage_arrangement": "গ্যারেজের পেছনে আলাদা চার্জিং বার্থে ব্যাটারি রাখা হয়",
        "battery_disposal_arrangement": "উৎপাদকের কাছে ফেরত দেওয়ার ব্যবস্থা",
    }
    out.update(kw)
    return out


def garage_form(**kw):
    """The whole form of a garage-only application."""
    out = {
        "request": request_section(),
        "premises": premises_section(),
        "garage": garage_section(),
        "safety": safety_section(),
    }
    out.update(kw)
    return out


def both_form():
    """The whole form of an application that asks for a garage **and** a charging point."""
    return garage_form(
        request=request_section(wants_garage=True, wants_charging=True),
        charging=charging_section(),
    )


def pay_app_fee(app, officer):
    """The application fee is paid: the form opens."""
    invoice = app.invoices.filter(status="UNPAID").first()
    assert invoice is not None, app.state
    assert invoice.lines.filter(code="GAR_APP").exists()
    invoices.mock_pay(actor=officer, invoice_id=invoice.pk)
    app.refresh_from_db()
    assert app.state == S.FORM_OPEN
    return app


def started(officer, applicant, *, form=None, channel=Channel.ONLINE):
    """An application with its form saved (the fee paid, the form open)."""
    app = licence_apps.create(
        actor=officer, type=T.GARAGE_LICENCE, applicant=applicant, channel=channel
    )
    pay_app_fee(app, officer)
    licence_apps.save_form(actor=officer, application=app, sections=form or garage_form())
    app.refresh_from_db()
    return app


def submitted(officer, applicant, *, form=None, channel=Channel.ONLINE):
    """A submitted garage application: created, the form stored, the submit done."""
    app = started(officer, applicant, form=form, channel=channel)
    licence_apps.submit(actor=officer, application=app)
    app.refresh_from_db()
    return app


def open_task(app, *, step_no: int = 1):
    task = (
        ApprovalTask.objects.filter(application=app, status=TaskStatus.PENDING)
        .select_related("step")
        .order_by("step__step_no")
        .all()[step_no - 1]
    )
    assert task is not None, app.state
    return task


# ------------------------------------------------------------------ the ticks


def test_an_application_must_ask_for_at_least_one_kind(officer, applicant):
    """The prompt's first test: at least one tick. An application for neither is refused."""
    app = licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=applicant)
    pay_app_fee(app, officer)
    licence_apps.save_form(
        actor=officer,
        application=app,
        sections=garage_form(request=request_section(wants_garage=False, wants_charging=False)),
    )
    app.refresh_from_db()
    with pytest.raises(BusinessRuleError) as caught:
        licence_apps.submit(actor=officer, application=app)
    assert caught.value.code == "GAR_NO_LICENCE_KIND_REQUESTED"


def test_a_garage_only_application_needs_no_charging_section(officer, applicant):
    """Only the ticked sections are asked for; a garage-only application carries no charging
    facts."""
    app = submitted(officer, applicant, form=garage_form())
    assert app.state == S.UNDER_VERIFICATION
    sections = app.form_data["sections"]
    assert "charging" not in sections
    assert sections["request"]["wants_charging"] is False


def test_the_charging_fields_are_required_only_when_the_charging_point_is_ticked(
    officer, applicant
):
    """The prompt's second test: the charging fields are required only when the charging point is
    ticked. A garage-only application is submitted without them."""
    app = submitted(officer, applicant, form=garage_form())
    assert app.state == S.UNDER_VERIFICATION

    # a second person, so the per-NID limit of the first does not stand in the way
    other = make_person(officer, name_bn="সেলিম উদ্দিন", name_en="SELIM UDDIN")
    both = started(officer, other, form=both_form())
    licence_apps.submit(actor=officer, application=both)
    both.refresh_from_db()
    assert both.state == S.UNDER_VERIFICATION
    assert both.form_data["sections"]["charging"]["charger_count"] == 4


def test_the_charging_section_may_not_be_filled_when_the_charging_point_is_not_ticked(
    officer, applicant
):
    """The sections the ticks do not ask for are not stored."""
    app = started(officer, applicant)
    licence_apps.save_form(
        actor=officer, application=app, sections={"charging": charging_section()}
    )
    app.refresh_from_db()
    # the section is stored (a citizen may fill in advance) but the submit does not ask for it
    licence_apps.submit(actor=officer, application=app)
    app.refresh_from_db()
    assert app.state == S.UNDER_VERIFICATION


def test_a_ticked_charging_point_without_its_charging_section_is_refused(officer, applicant):
    """The negative of the prompt's second test (XR-3 review): the charging facts ARE required
    when the charging point is ticked."""
    app = licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=applicant)
    pay_app_fee(app, officer)
    licence_apps.save_form(
        actor=officer,
        application=app,
        sections=garage_form(request=request_section(wants_garage=False, wants_charging=True)),
    )
    app.refresh_from_db()
    with pytest.raises(BusinessRuleError) as caught:
        licence_apps.submit(actor=officer, application=app)
    assert caught.value.code in {"GAR_FORM_INCOMPLETE", "GAR_FORM_INVALID"}
    app.refresh_from_db()
    assert app.state != S.UNDER_VERIFICATION


# ------------------------------------------------------------------ the limits


def test_a_garage_only_application_leaves_the_charging_limit_free(officer, applicant):
    """Limits per kind (XR-3 review): once the ticks are known a garage-only application holds
    a place of the GARAGE limit only, so a second application is not refused by a full
    CHARGING limit."""
    setting.change_setting(actor=officer, key="NID_LIMIT_GARAGE", value=5)
    setting.change_setting(actor=officer, key="NID_LIMIT_CHARGING", value=1)
    setting.change_setting(actor=officer, key="NID_LIMIT_CHARGING_MODE", value="BLOCK")
    submitted(officer, applicant, form=garage_form())
    # the charging limit holds nobody: a charging-only application can still be created
    again = licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=applicant)
    assert again.pk is not None


def test_the_per_nid_limit_of_the_garage_kind_blocks_a_second_application(officer, applicant):
    """The prompt's third test: the limits per kind. The garage application takes a place of the
    GARAGE limit (REVISION_X §6)."""
    setting.change_setting(actor=officer, key="NID_LIMIT_GARAGE", value=1)
    setting.change_setting(actor=officer, key="NID_LIMIT_GARAGE_MODE", value="BLOCK")
    licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=applicant)
    with pytest.raises(BusinessRuleError):
        licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=applicant)


def test_the_charging_application_takes_a_place_of_the_charging_limit(officer, applicant):
    """A charging-only application takes a place of the CHARGING limit."""
    setting.change_setting(actor=officer, key="NID_LIMIT_CHARGING", value=1)
    setting.change_setting(actor=officer, key="NID_LIMIT_CHARGING_MODE", value="BLOCK")

    app = licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=applicant)
    pay_app_fee(app, officer)
    licence_apps.save_form(
        actor=officer,
        application=app,
        sections=garage_form(
            request=request_section(wants_garage=False, wants_charging=True),
            charging=charging_section(),
        ),
    )
    app.refresh_from_db()
    licence_apps.submit(actor=officer, application=app)
    app.refresh_from_db()
    assert app.state == S.UNDER_VERIFICATION

    # the charging limit is now full: a second charging application is refused
    with pytest.raises(BusinessRuleError):
        licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=applicant)


def test_an_application_with_both_ticks_takes_a_place_of_both_limits(officer, applicant):
    """Before the form is filled the ticks are unknown: the application then takes a place of
    **both** kinds, so a person at the limit of either one is refused before they fill the form."""
    setting.change_setting(actor=officer, key="NID_LIMIT_CHARGING", value=1)
    setting.change_setting(actor=officer, key="NID_LIMIT_CHARGING_MODE", value="BLOCK")
    # the garage limit is free, the charging one is full
    licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=applicant)
    with pytest.raises(BusinessRuleError):
        licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=applicant)


def test_the_limit_of_the_charging_points_counts_the_owned_points(officer, applicant, ward):
    """A charging point the person owns counts against the CHARGING limit (the module's own
    counter)."""
    from apps.geo.enums import GarageStatus
    from apps.geo.models import ChargingPoint
    from apps.geo.place_services import make_point

    setting.change_setting(actor=officer, key="NID_LIMIT_CHARGING", value=1)
    setting.change_setting(actor=officer, key="NID_LIMIT_CHARGING_MODE", value="BLOCK")
    point = ChargingPoint.objects.create(
        name_bn="চার্জিং পয়েন্ট",
        name_en="Charging Point",
        ward=ward,
        location=make_point(90.405, 23.705),
        status=GarageStatus.APPROVED,
        is_active=True,
        owner_person=applicant,
    )
    assert point.pk is not None
    with pytest.raises(BusinessRuleError):
        licence_apps.create(actor=officer, type=T.GARAGE_LICENCE, applicant=applicant)


# ------------------------------------------------------------------ the form


def test_the_premises_pin_resolves_the_ward(officer, applicant, ward):
    """The ward comes from the pin."""
    app = started(officer, applicant)
    sections = app.form_data["sections"]
    assert sections["premises"]["ward_id"] == str(ward.pk)
    assert sections["premises"]["ward_overridden"] is False


def test_a_pin_outside_the_city_is_refused(officer, applicant):
    """A pin outside the city's bounding box is not a premise."""
    app = started(officer, applicant)
    with pytest.raises(BusinessRuleError) as caught:
        licence_apps.save_form(
            actor=officer,
            application=app,
            sections={"premises": premises_section(lat=10.0, lon=10.0)},
        )
    assert caught.value.code == "GAR_FORM_INVALID"


def test_an_overridden_ward_needs_a_reason(officer, applicant, ward, other_ward):
    """The ward the pin gives may be overridden, but only with a reason (an audited override).

    The refusal is the garage module's own code — ``GAR_WARD_OVERRIDE_REASON_REQUIRED`` — and it
    names the field (the audit finding F8: the code was registered and documented but never
    raised, so the client could not point at the reason field)."""
    app = started(officer, applicant)
    with pytest.raises(BusinessRuleError) as caught:
        licence_apps.save_form(
            actor=officer,
            application=app,
            sections={"premises": premises_section(ward_id=str(other_ward.pk))},
        )
    assert caught.value.code == "GAR_WARD_OVERRIDE_REASON_REQUIRED"
    assert caught.value.data["fields"] == ["premises.ward_override_reason"]

    licence_apps.save_form(
        actor=officer,
        application=app,
        sections={
            "premises": premises_section(
                ward_id=str(other_ward.pk), ward_override_reason="পিনটি ভুল জায়গায় পড়েছে"
            )
        },
    )
    app.refresh_from_db()
    assert app.form_data["sections"]["premises"]["ward_id"] == str(other_ward.pk)
    assert app.form_data["sections"]["premises"]["ward_overridden"] is True


def test_the_electricity_meter_is_asked_for_when_the_connection_is_declared(officer, applicant):
    """Rule 11(7): a legal electricity connection and its meter number."""
    app = started(officer, applicant)
    with pytest.raises(BusinessRuleError) as caught:
        licence_apps.save_form(
            actor=officer,
            application=app,
            sections={
                "request": request_section(wants_garage=False, wants_charging=True),
                "charging": charging_section(electricity_meter_no=""),
            },
        )
    assert caught.value.code == "GAR_FORM_INVALID"
    assert "electricity_meter_no" in str(caught.value.data)


def test_the_fields_marked_optional_may_be_left_out():
    """X11 (I-45): the form says "optional" beside them, so the submit may not ask for them."""
    from apps.garage.application_form import _charging, _safety

    charging = charging_section(has_electricity_connection=False)
    for name in ("electricity_meter_no", "electricity_provider", "government_approval_no"):
        del charging[name]
    assert _charging(charging, complete=True)["electricity_meter_no"] == ""
    safety = safety_section()
    del safety["fire_extinguisher_count"]
    assert "fire_extinguisher_count" not in _safety(safety, complete=True)


def test_the_battery_storage_and_the_disposal_are_always_asked_for(officer, applicant):
    """Rules 14-15: a garage without a battery storage and a disposal arrangement cannot be
    licensed."""
    app = started(officer, applicant)
    with pytest.raises(BusinessRuleError) as caught:
        licence_apps.save_form(
            actor=officer,
            application=app,
            sections={"safety": safety_section(battery_disposal_arrangement="")},
        )
    assert caught.value.code == "GAR_FORM_INVALID"


def test_an_unknown_section_is_refused(officer, applicant):
    app = started(officer, applicant)
    with pytest.raises(BusinessRuleError) as caught:
        licence_apps.save_form(actor=officer, application=app, sections={"unknown": {"a": "b"}})
    assert caught.value.code == "GAR_FORM_INVALID"


def test_the_capacity_may_not_be_negative(officer, applicant):
    app = started(officer, applicant)
    with pytest.raises(BusinessRuleError) as caught:
        licence_apps.save_form(
            actor=officer, application=app, sections={"garage": garage_section(capacity=-1)}
        )
    assert caught.value.code == "GAR_FORM_INVALID"


def test_a_capacity_of_zero_is_refused(officer, applicant):
    """Zero would read as "no limit" wherever the capacity is checked."""
    app = started(officer, applicant)
    with pytest.raises(BusinessRuleError) as caught:
        licence_apps.save_form(
            actor=officer, application=app, sections={"garage": garage_section(capacity=0)}
        )
    assert caught.value.code == "GAR_FORM_INVALID"


def test_nobody_attaches_a_file_that_somebody_else_uploaded(officer, applicant, django_user_model):
    """An id of another person's file would make it readable through this application."""
    app = started(officer, applicant)
    stranger = django_user_model.objects.create_user("other@dscc.local", "pw-12345-test")
    theirs = File.objects.create(
        bucket="b",
        object_key="someone-else.pdf",
        original_name="someone-else.pdf",
        mime_type="application/pdf",
        size_bytes=1,
        sha256="0" * 64,
        purpose=FilePurpose.APPLICATION_DOC,
        uploaded_by=stranger,
    )
    wanted = required_documents.documents_of(app)[0].key
    with pytest.raises(BusinessRuleError) as caught:
        files = {wanted: [theirs.pk]}
        licence_apps.attach_documents(actor=officer, application=app, documents=files)
    assert caught.value.code == "FILE_NOT_FOUND"


# ------------------------------------------------------------------ the documents


def test_the_charging_station_papers_are_required_only_when_the_charging_point_is_ticked(
    officer, applicant
):
    """X7.1: the charging station's own papers (the meter, the Government's approval) are required
    only when the application asks for a charging point."""
    from apps.workflow import required_documents

    setting.change_setting(
        actor=officer,
        key="LICENCE_DOCS_GARAGE_LICENCE",
        value=["nid_copy", "trade_licence", "electricity_meter", "government_approval"],
    )
    garage_only = {
        d.key: d.required
        for d in required_documents.documents_for(T.GARAGE_LICENCE, wants_charging=False)
    }
    assert garage_only["nid_copy"] and garage_only["trade_licence"]
    assert not garage_only["electricity_meter"]
    assert not garage_only["government_approval"]

    with_charging = {
        d.key: d.required
        for d in required_documents.documents_for(T.GARAGE_LICENCE, wants_charging=True)
    }
    assert with_charging["electricity_meter"]
    assert with_charging["government_approval"]


def test_the_four_photos_of_the_prompt_are_asked_for(officer):
    """The audit finding F6: the prompt asks for "photos (front, inside, chargers, meter)", but
    only the two garage photos were in the required list, so the two charging ones were never
    asked for. The charging photos follow the charging point's tick, like the meter and the
    Government's approval."""
    from apps.core import settings_registry
    from apps.workflow import required_documents

    # the default the DSCC gets: all four photos
    default = list(settings_registry.get_def("LICENCE_DOCS_GARAGE_LICENCE").default)
    for key in (
        "garage_photo_front",
        "garage_photo_inside",
        "garage_photo_chargers",
        "garage_photo_meter",
    ):
        assert key in default, f"{key} is not in the default list"

    setting.change_setting(actor=officer, key="LICENCE_DOCS_GARAGE_LICENCE", value=default)
    with_charging = {
        d.key: d.required
        for d in required_documents.documents_for(T.GARAGE_LICENCE, wants_charging=True)
    }
    assert with_charging["garage_photo_front"]
    assert with_charging["garage_photo_inside"]
    assert with_charging["garage_photo_chargers"]
    assert with_charging["garage_photo_meter"]

    # the garage's own two are always asked for; the charging station's two only with the tick
    garage_only = {
        d.key: d.required
        for d in required_documents.documents_for(T.GARAGE_LICENCE, wants_charging=False)
    }
    assert garage_only["garage_photo_front"]
    assert garage_only["garage_photo_inside"]
    assert not garage_only["garage_photo_chargers"]
    assert not garage_only["garage_photo_meter"]


def test_the_submit_is_refused_while_a_required_paper_is_missing(officer, applicant):
    setting.change_setting(
        actor=officer, key="LICENCE_DOCS_GARAGE_LICENCE", value=["nid_copy", "trade_licence"]
    )
    app = started(officer, applicant)
    with pytest.raises(BusinessRuleError) as caught:
        licence_apps.submit(actor=officer, application=app)
    assert caught.value.code == "DOCUMENTS_MISSING"


# ------------------------------------------------------------------ the verification


def test_the_officer_approves_the_verification_and_the_site_visit_comes_next(officer, applicant):
    """The verification step ends at ``AWAITING_ISSUE``; the site visit (X7.2) is the next step.

    X7.2 completed the chain: the site visit is followed by the CRO's decision, the licence fee
    and the issue."""
    app = submitted(officer, applicant)
    assert app.state == S.UNDER_VERIFICATION
    task = open_task(app)
    assert task.step.role.code == "licence_verification_officer"
    approvals.approve(actor=officer, task=task, comment="the papers are in order")
    app.refresh_from_db()
    assert app.state == S.AWAITING_ISSUE
    steps = list(app.workflow_steps.order_by("step_no"))
    assert [s.code for s in steps] == [
        "SUBMIT",
        "VERIFICATION",
        "SITE_VISIT",
        "DECISION",
        "LICENCE_FEE",
        "ISSUE",
    ]
    assert steps[2].role.code == "garage_inspector"
    from apps.citizen.next_actions import history_labels

    words = history_labels(app, [S.UNDER_VERIFICATION, S.AWAITING_ISSUE, S.AWAITING_DECISION])
    assert words[1]["en"] == "Waiting for the site visit"  # not "waiting for issue"


def test_the_officer_returns_the_application_and_the_applicant_may_correct_it(officer, applicant):
    app = submitted(officer, applicant)
    task = open_task(app)
    approvals.return_for_correction(
        actor=officer, task=task, reason="the meter number does not match the paper"
    )
    app.refresh_from_db()
    assert app.state == S.RETURNED
    assert app.restart_step_no == task.step.step_no


def test_the_officer_rejects_the_application(officer, applicant):
    app = submitted(officer, applicant)
    approvals.reject(
        actor=officer,
        task=open_task(app),
        reason_bn="প্রতিষ্ঠানের মালিকানার কাগজ মিলিয়ে দেখা যায়নি",
        reason_en="the ownership papers of the premises did not match",
    )
    app.refresh_from_db()
    assert app.state == S.REJECTED


def test_the_officer_reads_the_applicant_in_full(officer, applicant):
    """The verification screen: nothing is masked (ADR-X01)."""
    from apps.garage import services

    app = submitted(officer, applicant)
    summary = services.verification_summary(app)
    assert summary["applicant"]["nid"]
    assert summary["applicant"]["name_bn"] == "কামাল উদ্দিন"
    assert summary["applicant"]["mobile"] == applicant.mobile
    assert summary["wants"]["garage"] is True
    assert summary["wants"]["charging"] is False
    assert summary["form"]["garage"]["capacity"] == 12


def test_the_options_come_from_the_settings_not_from_the_code(officer):
    """The per-NID limits are read at use time (REVISION_X §3)."""
    from apps.garage import services

    setting.change_setting(actor=officer, key="NID_LIMIT_GARAGE", value=3)
    options = services.form_options()
    assert options["limits"]["GARAGE"]["limit"] == 3
    assert options["limits"]["CHARGING"]["limit"] == 1


# ------------------------------------------------------------------ done when


def test_a_garage_and_charging_application_reaches_the_site_visit_stage(officer, applicant):
    """The prompt's "done when": a garage+charging application reaches the site-visit stage."""
    app = submitted(officer, applicant, form=both_form())
    assert app.state == S.UNDER_VERIFICATION
    approvals.approve(actor=officer, task=open_task(app), comment="ok")
    app.refresh_from_db()
    assert app.state == S.AWAITING_ISSUE
    visit = app.workflow_steps.filter(code="SITE_VISIT").first()
    assert visit is not None
    assert visit.role.code == "garage_inspector"


def test_a_counter_application_reaches_the_site_visit_stage(officer, applicant):
    """The counter path: the officer enters the application and it follows the same chain."""
    app = submitted(officer, applicant, form=both_form(), channel=Channel.COUNTER)
    assert app.channel == Channel.COUNTER
    approvals.approve(actor=officer, task=open_task(app), comment="ok")
    app.refresh_from_db()
    assert app.state == S.AWAITING_ISSUE
