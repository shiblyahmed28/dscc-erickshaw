# ruff: noqa: F811
"""W6.2: the inspector's three ticks, countersign rules, re-inspection settings, checklist
versions and the five Schedule IV items on Form-4."""

from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest

from apps.compliance import services
from apps.compliance.models import Checklist
from apps.compliance.tests.helpers import all_parts_match, complete, form4_items, police_setting
from apps.compliance.tests.test_fitness import (  # noqa: F401  (fixtures and helpers)
    _text,
    api,
    case,
    fees_on,
    object_store,
    run,
    seeded,
)
from apps.core import pii
from apps.core.exceptions import BusinessRuleError
from apps.iam.enums import ScopeType
from apps.iam.models import Role, UserRole
from apps.police.models import PoliceDivision
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401

pytestmark = pytest.mark.django_db
URL = "/api/v1/compliance/"
TICKS = {"documents": True, "nid": True, "chassis": True}


def _fill(case, insp, **over):
    measured = {"HORN": 38, "SPEED_CONTROLLER": 24, **over}
    services.record_results(
        actor=case["police_inspector"],
        inspection=insp,
        results=[
            {"item": i.code, "passed": True, "measured_value": measured.get(i.code)}
            for i in insp.checklist.items.all()
        ],
    )


def _start(case, **kw):
    return services.start_inspection(
        actor=case["police_inspector"],
        vehicle=case["vehicle"],
        application_id=case["app"].pk,
        **kw,
    )


# ------------------------------------------------------------------ the three ticks


@pytest.mark.parametrize("missing", ["documents", "nid", "chassis"])
def test_a_pass_of_an_application_needs_every_tick(case, missing):
    insp = _start(case)
    _fill(case, insp)
    services.record_verification(
        actor=case["police_inspector"],
        inspection=insp,
        verification={**TICKS, missing: False},
        serial_matches=all_parts_match(insp),
    )
    with pytest.raises(BusinessRuleError) as e:
        services.complete_inspection(actor=case["police_inspector"], inspection=insp)
    assert e.value.code == "INSPECTION_VERIFICATION_REQUIRED"
    services.record_verification(
        actor=case["police_inspector"], inspection=insp, verification={missing: True}
    )
    assert (
        services.complete_inspection(actor=case["police_inspector"], inspection=insp).result
        == "PASS"
    )


def test_an_inspection_without_an_application_needs_no_ticks(case):
    insp = services.start_inspection(actor=case["police_inspector"], vehicle=case["vehicle"])
    _fill(case, insp)
    done = services.complete_inspection(actor=case["police_inspector"], inspection=insp)
    assert done.result == "PASS" and done.verification == {}


def test_a_failed_inspection_does_not_need_the_ticks(case):
    insp = _start(case)
    _fill(case, insp, HORN=45)
    assert (
        services.complete_inspection(actor=case["police_inspector"], inspection=insp).result
        == "FAIL"
    )


def test_ticks_and_notes_are_audited_validated_and_locked_after_completion(case):
    from apps.core.models import AuditLog

    insp = _start(case)
    with pytest.raises(BusinessRuleError):
        services.record_verification(
            actor=case["police_inspector"], inspection=insp, verification={"colour": True}
        )
    services.record_verification(
        actor=case["police_inspector"], inspection=insp, verification=TICKS, notes="  looks fine "
    )
    insp.refresh_from_db()
    assert insp.verification == TICKS and insp.notes == "looks fine"
    assert AuditLog.objects.filter(entity="compliance.inspection", entity_id=insp.pk).exists()
    _fill(case, insp)
    services.record_verification(
        actor=case["police_inspector"], inspection=insp, serial_matches=all_parts_match(insp)
    )
    services.complete_inspection(actor=case["police_inspector"], inspection=insp)
    with pytest.raises(BusinessRuleError) as e:
        services.record_verification(actor=case["police_inspector"], inspection=insp, notes="x")
    assert e.value.code == "INSPECTION_NOT_OPEN"


def test_the_declared_battery_is_compared_with_the_manufacturers(case):
    """X11 (I-52): the vehicle step promises it, and a wrong number must be marked."""
    from apps.fleet.models import Battery

    insp = _start(case)
    app = case["app"]
    battery, _ = Battery.objects.update_or_create(
        chassis=app.vehicle.chassis_master,
        defaults={"serial_no": "BT-1", "type": "LITHIUM_ION", "count": 1, "capacity_ah": 100},
    )

    def rows(serial: str, ah: str) -> dict[str, Any]:
        app.form_data["vehicle"]["applicant_battery"] = {"serial_no": serial, "capacity_ah": ah}
        app.save(update_fields=["form_data"])
        got = api(case["police_inspector"]).get(f"{URL}inspections/{insp.pk}/context/").json()
        return {r["key"]: r for r in got["comparison"]["rows"]}

    good = rows("bt-1", "100")
    assert good["battery_no"]["match"] is True and good["battery_ah"]["match"] is True
    wrong = rows("BT-2", "80")
    assert wrong["battery_no"]["match"] is False and wrong["battery_ah"]["match"] is False
    left_out = rows("", "")
    assert left_out["battery_no"]["match"] is None  # optional: nothing to compare, no mismatch
    assert left_out["battery_no"]["manufacturer"] == battery.serial_no


def test_the_context_api_shows_the_comparison_and_the_full_nid(case):
    insp = _start(case)
    got = api(case["police_inspector"]).get(f"{URL}inspections/{insp.pk}/context/")
    assert got.status_code == 200, got.content
    body = got.json()
    assert body["application"]["application_no"] == case["app"].application_no
    assert {r["key"] for r in body["comparison"]["rows"]} >= {"chassis_no", "motor_no", "seats"}
    # X4.2: the stub became the vehicle's cases and accidents; this one has none
    assert body["violations"] == {"available": True, "items": []}
    assert body["verification"] == {"documents": False, "nid": False, "chassis": False}
    text = got.content.decode()
    person = case["app"].applicant_person
    # the check always runs: a person without a NID would make this test pass without testing
    # anything (X2.1 review, low)
    assert person is not None and person.nid_last4, "the case's applicant must have a NID"
    assert pii.plain_nid(person) in text  # in full (ADR-X01)
    assert "nid_encrypted" not in text and "nid_hash" not in text


# ------------------------------------------------------------------ countersign rules


def _inspector_who_also_countersigns(person):
    user = person("police_inspector")
    UserRole.objects.create(
        user=user,
        role=Role.objects.get(code="police_countersigner"),
        scope_type=ScopeType.ALL,
        scope_ids=[],
    )
    from apps.iam import access

    access.bump_user_version(user.pk)
    return user


@pytest.mark.parametrize("allowed", [True, False])
def test_the_inspector_countersigns_only_when_the_setting_allows(case, person, allowed):
    police_setting("COUNTERSIGN_SAME_OFFICER_ALLOWED", allowed)
    both = _inspector_who_also_countersigns(person)
    case["police_inspector"] = both
    cert = run(case).certificate
    if allowed:
        assert services.countersign_certificate(actor=both, certificate=cert).status == "VALID"
    else:
        with pytest.raises(BusinessRuleError) as e:
            services.countersign_certificate(actor=both, certificate=cert)
        assert e.value.code == "COUNTERSIGN_SAME_OFFICER"
    # somebody else always may
    other = services.countersign_certificate if not allowed else None
    if other:
        assert other(actor=case["traffic"], certificate=cert).status == "VALID"


def _division(code):
    return PoliceDivision.objects.create(code=code, name_bn=code, name_en=code)


def _countersigner_of(person, division_ids):
    user = person("police_countersigner")
    UserRole.objects.filter(user=user).update(
        scope_type=ScopeType.POLICE_DIVISION, scope_ids=[d.pk for d in division_ids]
    )
    from apps.iam import access

    access.bump_user_version(user.pk)
    return user


@pytest.mark.parametrize("only", [True, False])
def test_countersigning_in_another_division_depends_on_the_setting(case, person, only):
    police_setting("COUNTERSIGN_SAME_DIVISION_ONLY", only)
    mine, other = _division("MINE"), _division("OTHER")
    app = case["app"]
    app.police_division = mine
    app.save(update_fields=["police_division"])
    cert = run(case).certificate
    outsider = _countersigner_of(person, [other])
    if only:
        with pytest.raises(BusinessRuleError) as e:
            services.countersign_certificate(actor=outsider, certificate=cert)
        assert e.value.code == "COUNTERSIGN_OTHER_DIVISION"
        insider = _countersigner_of(person, [mine])
        assert services.countersign_certificate(actor=insider, certificate=cert).status == "VALID"
    else:
        assert services.countersign_certificate(actor=outsider, certificate=cert).status == "VALID"


# ------------------------------------------------------------------ re-inspection settings


def _failed(case):
    insp = run(case, {"HORN": 45})
    assert insp.result == "FAIL"
    return insp


def test_a_reinspection_is_refused_when_the_setting_is_off(case):
    police_setting("REINSPECTION_ALLOWED", False)
    _failed(case)
    with pytest.raises(BusinessRuleError) as e:
        _start(case, kind="REINSPECTION")
    assert e.value.code == "REINSPECTION_NOT_ALLOWED"
    assert services.reinspection_left(case["vehicle"], case["app"].pk) == 0


def test_the_number_of_reinspections_is_limited(case):
    police_setting("REINSPECTION_MAX", 1)
    _failed(case)
    again = _start(case, kind="REINSPECTION")
    _fill(case, again, HORN=45)
    complete(actor=case["police_inspector"], inspection=again)
    with pytest.raises(BusinessRuleError) as e:
        _start(case, kind="REINSPECTION")
    assert e.value.code == "REINSPECTION_LIMIT"
    assert services.reinspection_left(case["vehicle"], case["app"].pk) == 0


# ------------------------------------------------------------------ checklist versions


def test_a_new_checklist_version_ends_the_old_one_and_started_inspections_keep_theirs(case):
    insp = _start(case)
    old = insp.checklist
    new = services.create_checklist_version(
        actor=case["police_inspector"],
        version="v2",
        effective_from=date(2027, 1, 1),
        items=form4_items(
            {"code": "ROPS", "name_bn": "রোল বার", "name_en": "Roll bar", "is_mandatory": False}
        ),
    )
    old.refresh_from_db()
    insp.refresh_from_db()
    assert old.effective_to == date(2027, 1, 1) and insp.checklist_id == old.pk
    assert {i.code for i in new.items.all()} >= {"BRAKES", "ROPS"}
    assert Checklist.objects.filter(effective_to__isnull=True).count() == 1
    with pytest.raises(BusinessRuleError) as e:
        services.create_checklist_version(
            actor=case["police_inspector"], version="v3", effective_from=date(2027, 2, 1), items=[]
        )
    assert e.value.code == "CHECKLIST_ITEMS_INVALID"


# ------------------------------------------------------------------ Form-4


def test_form4_prints_the_five_gazette_items_and_not_the_other_checklist_items(
    case, object_store, pdf_html
):
    insp = run(case)
    page = pdf_html("fitness_certificate")
    names = dict(insp.results.values_list("item__code", "item__name_bn"))
    printed = ("BRAKES", "LIGHTS", "HORN", "SPEED_CONTROLLER", "CHASSIS_BODY")
    assert all(f"<li>{names[code]}" in page for code in printed)
    assert page.count("<li>") == len(printed)


# ------------------------------------------------------------------ review fixes (M1-M8)


def test_an_inspection_cannot_link_an_application_of_another_vehicle(case):
    import uuid

    with pytest.raises(BusinessRuleError) as e:
        services.start_inspection(
            actor=case["police_inspector"], vehicle=case["vehicle"], application_id=uuid.uuid4()
        )
    assert e.value.code == "INSPECTION_APPLICATION_MISMATCH"


def test_after_a_failure_another_kind_does_not_escape_the_reinspection_limits(case):
    police_setting("REINSPECTION_ALLOWED", False)
    _failed(case)
    with pytest.raises(BusinessRuleError) as e:
        _start(case, kind="INITIAL")  # the API takes ``kind`` from the client
    assert e.value.code == "REINSPECTION_NOT_ALLOWED"
    police_setting("REINSPECTION_ALLOWED", True)
    assert _start(case, kind="INITIAL").kind == "REINSPECTION"


def test_fee_again_bills_a_new_invoice_for_a_reinspection(case, fees_on):
    from apps.finance import invoices

    police_setting("REINSPECTION_FEE_AGAIN", True)
    first = _start(case)
    invoices.mock_pay(actor=case["police_inspector"], invoice_id=first.invoice_id)
    _fill(case, first, HORN=45)
    complete(actor=case["police_inspector"], inspection=first)
    again = _start(case, kind="REINSPECTION")
    assert again.invoice_id is not None and again.invoice_id != first.invoice_id
    assert again.invoice.status == "UNPAID"


def test_a_checklist_version_must_keep_the_five_schedule_iv_items_and_be_well_formed(case):
    from apps.compliance.tests.helpers import form4_items

    actor = case["police_inspector"]

    def publish(items, **kw):
        return services.create_checklist_version(
            actor=actor, version=kw.pop("version", "vx"), effective_from=date(2030, 1, 1),
            items=items, **kw,
        )  # fmt: skip

    five = form4_items()
    with pytest.raises(BusinessRuleError) as e:
        publish(five[:4])
    assert e.value.code == "CHECKLIST_FORM4_ITEMS" and "CHASSIS_BODY" in e.value.message_en
    with pytest.raises(BusinessRuleError) as e:
        publish([*five, five[0]])
    assert e.value.code == "CHECKLIST_DUPLICATE_CODE"
    with pytest.raises(BusinessRuleError) as e:
        publish([*five, {"code": "X", "name_bn": "x", "name_en": "x", "limit_rule": "NOPE"}])
    assert e.value.code == "CHECKLIST_LIMIT_RULE_UNKNOWN"
    ok = publish(
        [*five, {"code": "X", "name_bn": "x", "name_en": "x", "limit_rule": "HORN_MAX_DB"}]
    )
    assert ok.items.count() == 6
    with pytest.raises(BusinessRuleError) as e:  # not after the version now in force
        services.create_checklist_version(
            actor=actor, version="vy", effective_from=date(2029, 1, 1), items=five
        )
    assert e.value.code == "CHECKLIST_DATE_ORDER"


def test_the_checklist_api_is_for_police_settings_only_and_refuses_bad_input(case, person):
    body = {
        "version": "v9",
        "effective_from": "2031-01-01",
        "items": [{"code": "BRAKES", "name_bn": "ব", "name_en": "Brakes"}],
    }
    assert (
        api(case["police_inspector"]).post(f"{URL}checklists/", body, format="json").status_code
        == 403
    )
    admin = person("police_admin")
    got = api(admin).post(f"{URL}checklists/", body, format="json")
    assert got.status_code == 422 and got.json()["code"] == "CHECKLIST_FORM4_ITEMS"


def test_simulated_countersign_skips_the_rules_only_inside_its_block(case, person):
    police_setting("COUNTERSIGN_SAME_OFFICER_ALLOWED", False)
    both = _inspector_who_also_countersigns(person)
    case["police_inspector"] = both
    cert = run(case).certificate
    with services.simulated_countersign():
        services.check_countersign_rules(both, cert.inspection)  # skipped
    with pytest.raises(BusinessRuleError):  # enforced again after the block
        services.check_countersign_rules(both, cert.inspection)
    # the HTTP path never skips it
    out = api(both).post(f"{URL}certificates/{cert.pk}/countersign/")
    assert out.status_code == 422 and out.json()["code"] == "COUNTERSIGN_SAME_OFFICER"


def test_division_rule_edges(case, person):
    police_setting("COUNTERSIGN_SAME_DIVISION_ONLY", True)
    mine = _division("EDGE")
    cert = run(case).certificate
    zone_only = person("police_countersigner")  # a zone scope, no division
    # an application nobody routed yet: any countersigner passes the division rule
    services.check_countersign_rules(zone_only, cert.inspection)
    app = case["app"]
    app.police_division = mine
    app.save(update_fields=["police_division"])
    with pytest.raises(BusinessRuleError) as e:  # routed: a zone scope is not a division scope
        services.check_countersign_rules(zone_only, cert.inspection)
    assert e.value.code == "COUNTERSIGN_OTHER_DIVISION"
    everywhere = person("police_countersigner", scope=ScopeType.ALL)
    services.check_countersign_rules(everywhere, cert.inspection)  # an ALL scope always does


def test_the_context_shows_the_full_nid(case):
    insp = _start(case)
    got = api(case["police_inspector"]).get(f"{URL}inspections/{insp.pk}/context/")
    nid = got.json()["nid"]
    person_row = case["app"].applicant_person
    assert nid["has_nid"] and nid["nid"] == pii.plain_nid(person_row) and "•" not in nid["nid"]
    assert "masked" not in nid
    text = got.content.decode()
    assert "nid_encrypted" not in text and "nid_hash" not in text


def test_fitness_documents_makes_form4_and_form1_and_never_blocks_the_chain(
    case, object_store, monkeypatch
):
    from apps.workflow.engine import _fitness_documents
    from apps.workflow.models import ApplicationEvent

    cert = run(case).certificate
    services.countersign_certificate(actor=case["traffic"], certificate=cert)
    app, actor = case["app"], case["traffic"]
    step = SimpleNamespace(code="FITNESS_DOCUMENTS")
    assert _fitness_documents(app, step, actor) is True
    made = ApplicationEvent.objects.filter(application=app, data__system="FITNESS_DOCUMENTS")
    assert made.latest("at").data["form4"] is True and made.latest("at").data["form1"] is True

    def boom(*a, **k):
        raise RuntimeError("pdf engine down")

    monkeypatch.setattr("apps.compliance.documents.render_certificate", boom)
    assert _fitness_documents(app, step, actor) is True
    assert made.latest("at").data["form4"] is False


def test_the_super_administrator_is_exempt_from_both_countersign_rules(case, person):
    police_setting("COUNTERSIGN_SAME_OFFICER_ALLOWED", False)
    police_setting("COUNTERSIGN_SAME_DIVISION_ONLY", True)
    boss = person("super_admin", scope=ScopeType.ALL)
    app = case["app"]
    app.police_division = _division("BOSS")
    app.save(update_fields=["police_division"])
    case["police_inspector"] = boss
    cert = run(case).certificate  # the super admin inspected it ...
    assert cert.inspection.inspector_id == boss.pk
    signed = services.countersign_certificate(actor=boss, certificate=cert)  # ... and signs it
    assert signed.status == "VALID"


def test_starting_the_inspection_marks_the_confirmed_booking_done(case):
    from apps.police.enums import BookingStatus
    from apps.police.models import InspectionBooking

    division = _division("BK")
    booking = InspectionBooking.objects.create(
        application=case["app"], division=division, status=BookingStatus.CONFIRMED
    )
    _start(case)
    booking.refresh_from_db()
    assert booking.status == BookingStatus.DONE


def test_an_empty_optional_field_is_not_a_mismatch():
    """Manual testing: a controller number the applicant left empty read "does not match"."""
    from types import SimpleNamespace

    from apps.workflow import inspection_context

    shared = {
        "chassis_no": "AB1",
        "chassis_no_raw": "AB1",
        "motor_no": "M1",
        "motor_no_raw": "M1",
        "manufacture_year": 2026,
    }
    master = SimpleNamespace(
        **shared,
        controller_no="CTL-1",
        model="M",
        approved_model=None,
        colour="green",
        seat_capacity=2,
        speed_limiter_kmh=25,
        horn_db=38,
        speedometer_fitted=True,
        manufacturer=SimpleNamespace(name_en="Maker"),
    )
    vehicle = SimpleNamespace(
        **shared,
        chassis_master=master,
        controller_no="",
        model=SimpleNamespace(model_name="M"),
        manufacturer_name_text="",
        body_colour="green",
        passenger_capacity=2,
    )
    got = inspection_context.comparison(vehicle)  # type: ignore[arg-type]  # stand-in rows
    assert got["mismatches"] == []
    assert next(r for r in got["rows"] if r["key"] == "controller_no")["match"] is None


def test_the_certificate_describes_the_seats_in_bangla():
    from types import SimpleNamespace

    from apps.compliance.documents import vehicle_description

    vehicle = SimpleNamespace(model=None, manufacturer_name_text="মেঘনা", passenger_capacity=2)
    inspection: Any = SimpleNamespace(vehicle=vehicle)
    assert vehicle_description(inspection) == "মেঘনা · ২ আসন"
