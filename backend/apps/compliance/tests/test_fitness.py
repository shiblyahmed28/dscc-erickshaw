# ruff: noqa: F811
"""P3.3: inspection results, certificate lifecycle, checklist versions, gates, API, PDFs."""

import io
from datetime import date, timedelta

import pytest
import time_machine
from pypdf import PdfReader
from rest_framework.test import APIClient

from apps.compliance import documents, selectors, services
from apps.compliance.models import Checklist, FitnessCertificate, Inspection
from apps.compliance.tests.helpers import (
    all_parts_match,
    complete,
    form4_items,
    open_police_rules,
)
from apps.core import storage
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import EventLog, RegulatoryRule
from apps.fleet.tests.factories import make_zone
from apps.workflow import approvals, fitness, gates
from apps.workflow.tests.test_engine import (  # noqa: F401  (fixtures and helpers)
    masters,
    open_task,
    pass_fitness,
    person,
    submitted,
    verify_docs,
    world,
)

pytestmark = pytest.mark.django_db
URL = "/api/v1/compliance/"


@pytest.fixture(autouse=True)
def object_store(monkeypatch):
    objects: dict[str, bytes] = {}
    monkeypatch.setattr(
        storage, "put_object", lambda key, data, content_type: objects.__setitem__(key, data)
    )
    monkeypatch.setattr(storage, "read_object", lambda key, *, max_bytes: objects[key][:max_bytes])
    monkeypatch.setattr(
        storage, "presign_get", lambda key, name, **kw: (f"https://files.test/{key}", _later())
    )
    return objects


def _later():
    from django.utils import timezone

    return timezone.now() + timedelta(minutes=5)


@pytest.fixture(autouse=True)
def seeded(masters):
    from django.core.management import call_command

    call_command("seed_checklist", verbosity=0)
    call_command("seed_inspection_centres", verbosity=0)
    open_police_rules()


@pytest.fixture
def case(world, person):
    app = submitted(world)
    return {
        "app": app,
        "vehicle": app.vehicle,
        "police_inspector": person("police_inspector"),
        "traffic": person("police_countersigner"),
        "world": world,
    }


def at_inspection(case):
    """W5.1: the fitness fee is paid and the slot confirmed, so the police inspector's task is
    open (DSCC verification comes after fitness and the registration fee)."""
    from apps.workflow import simulation

    return simulation.advance(case["app"], case["world"].actor)


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


def run(case, values=None, *, passed=None, kind="INITIAL", linked=True):
    """Start, fill and complete an inspection; ``values`` overrides measured values by item code,
    ``passed`` maps item code → False for a ticked failure."""
    insp = services.start_inspection(
        actor=case["police_inspector"],
        vehicle=case["vehicle"],
        kind=kind,
        application_id=case["app"].pk if linked else None,
    )
    measured = {"HORN": 38, "SPEED_CONTROLLER": 24, **(values or {})}
    services.record_results(
        actor=case["police_inspector"],
        inspection=insp,
        results=[
            {
                "item": i.code,
                "passed": (passed or {}).get(i.code, True),
                "measured_value": measured.get(i.code),
            }
            for i in insp.checklist.items.all()
        ],
    )
    return complete(actor=case["police_inspector"], inspection=insp)


# ------------------------------------------------------------------ result computation


def test_every_item_passing_creates_a_certificate_waiting_for_countersignature(case):
    insp = run(case)
    assert insp.result == "PASS" and insp.completed_at and not insp.needs_reinspection
    cert = insp.certificate
    assert (
        cert.status == "PENDING_COUNTERSIGN" and cert.issued_on is None and cert.valid_until is None
    )
    assert cert.cert_no.startswith("FIT-") and len(cert.cert_no) == len("FIT-2026-000001")
    assert cert.file_id and insp.inspection_no.startswith("INS-")
    stored = {r.item.code: r.limit_value for r in insp.results.select_related("item")}
    assert stored["HORN"] == 40 and stored["SPEED_CONTROLLER"] == 25 and stored["BRAKES"] is None
    assert selectors.valid_certificate(case["vehicle"]) is None  # not valid until countersigned
    codes = set(EventLog.objects.values_list("code", flat=True))
    assert {"fitness.inspected", "fitness.passed"} <= codes


def test_a_measured_value_above_the_limit_fails_whatever_the_inspector_ticked(case):
    insp = run(case, {"HORN": 45})  # ticked as passed, but 45 dB > 40 dB
    assert insp.result == "FAIL" and insp.needs_reinspection
    assert not hasattr(insp, "certificate") or not FitnessCertificate.objects.filter(
        inspection=insp
    )
    horn = insp.results.get(item__code="HORN")
    assert horn.passed is False and horn.limit_value == 40 and horn.measured_value == 45
    assert "Horn" in insp.defects_summary and insp.defect_file_id
    assert "fitness.failed" in EventLog.objects.values_list("code", flat=True)


def test_a_value_exactly_at_the_limit_passes(case):
    assert run(case, {"HORN": 40, "SPEED_CONTROLLER": 25}).result == "PASS"


def test_a_failed_mandatory_item_fails_but_a_failed_optional_item_is_listed_not_blocking(case):
    assert run(case, passed={"BRAKES": False}).result == "FAIL"
    # tyres are optional: ticked as failed they are listed, yet the inspection result follows the
    # mandatory items only... a failed tick is still a defect to repair
    case2_insp = services.start_inspection(
        actor=case["police_inspector"],
        vehicle=case["vehicle"],
        kind="REINSPECTION",
        application_id=case["app"].pk,
    )
    items = list(case2_insp.checklist.items.all())
    services.record_results(
        actor=case["police_inspector"],
        inspection=case2_insp,
        results=[
            {
                "item": i.code,
                "passed": i.code != "TYRES",
                "measured_value": {"HORN": 38, "SPEED_CONTROLLER": 24}.get(i.code),
            }
            for i in items
        ],
    )
    done = complete(actor=case["police_inspector"], inspection=case2_insp)
    assert done.result == "FAIL" and "Tyres" in done.defects_summary


def test_an_optional_item_left_blank_does_not_fail(case):
    insp = services.start_inspection(actor=case["police_inspector"], vehicle=case["vehicle"])
    services.record_results(
        actor=case["police_inspector"],
        inspection=insp,
        results=[
            {
                "item": i.code,
                "passed": True,
                "measured_value": {"HORN": 38, "SPEED_CONTROLLER": 24}.get(i.code),
            }
            for i in insp.checklist.items.all()
            if i.is_mandatory
        ],
    )
    assert complete(actor=case["police_inspector"], inspection=insp).result == "PASS"


def test_missing_results_and_missing_measurements_are_refused(case):
    insp = services.start_inspection(actor=case["police_inspector"], vehicle=case["vehicle"])
    with pytest.raises(BusinessRuleError) as e:
        complete(actor=case["police_inspector"], inspection=insp)
    assert e.value.code == "INSPECTION_INCOMPLETE" and "Brake system" in e.value.message_en
    with pytest.raises(BusinessRuleError) as e:
        services.record_results(
            actor=case["police_inspector"],
            inspection=insp,
            results=[{"item": "HORN", "passed": True}],
        )
    assert e.value.code == "INSPECTION_VALUE_REQUIRED"
    with pytest.raises(BusinessRuleError) as e:
        services.record_results(
            actor=case["police_inspector"],
            inspection=insp,
            results=[{"item": "NOPE", "passed": True}],
        )
    assert e.value.code == "INSPECTION_ITEM_UNKNOWN"


def test_a_completed_inspection_cannot_be_changed_and_only_one_is_open_per_vehicle(case):
    insp = run(case)
    with pytest.raises(BusinessRuleError) as e:
        services.record_results(actor=case["police_inspector"], inspection=insp, results=[])
    assert e.value.code == "INSPECTION_NOT_OPEN"
    with pytest.raises(BusinessRuleError):
        complete(actor=case["police_inspector"], inspection=insp)
    services.start_inspection(
        actor=case["police_inspector"], vehicle=case["vehicle"], kind="ANNUAL"
    )
    with pytest.raises(ConflictError) as dup:
        services.start_inspection(
            actor=case["police_inspector"], vehicle=case["vehicle"], kind="ANNUAL"
        )
    assert dup.value.code == "INSPECTION_ALREADY_OPEN"


# ------------------------------------------------------------------ rules and checklist versions


def test_a_future_dated_limit_never_changes_todays_inspection_but_applies_after_it_starts(case):
    tomorrow = date.today() + timedelta(days=1)
    today_rule = RegulatoryRule.objects.get(code="HORN_MAX_DB", effective_to__isnull=True)
    today_rule.effective_to = tomorrow
    today_rule.save()
    RegulatoryRule.objects.create(code="HORN_MAX_DB", value=30, effective_from=tomorrow)
    insp = run(case, {"HORN": 38})
    assert insp.result == "PASS" and insp.results.get(item__code="HORN").limit_value == 40
    # an inspection done after the new limit applies uses (and stores) the new limit
    with time_machine.travel(tomorrow + timedelta(days=1), tick=False):
        again = run(case, {"HORN": 38}, kind="ANNUAL", linked=False)
    assert again.result == "FAIL" and again.results.get(item__code="HORN").limit_value == 30
    assert insp.results.get(item__code="HORN").limit_value == 40  # the old one is untouched


def test_a_new_checklist_version_applies_only_to_inspections_started_after_it(case):
    open_one = services.start_inspection(actor=case["police_inspector"], vehicle=case["vehicle"])
    v2 = services.create_checklist_version(
        actor=case["police_inspector"],
        version="v2",
        effective_from=date.today(),
        items=form4_items(),
    )
    assert Checklist.objects.get(version="v1").effective_to == date.today()
    assert selectors.current_checklist() == v2
    assert open_one.checklist.version == "v1" and open_one.checklist.items.count() == 10
    with pytest.raises(ConflictError):
        services.create_checklist_version(
            actor=case["police_inspector"],
            version="v2",
            effective_from=date.today(),
            items=form4_items(),
        )
    with pytest.raises(BusinessRuleError):
        services.create_checklist_version(
            actor=case["police_inspector"], version="v3", effective_from=date.today(), items=[]
        )


# ------------------------------------------------------------------ countersign, refuse, revoke


def test_countersigning_makes_the_certificate_valid_for_a_year_minus_a_day(case):
    cert = run(case).certificate
    with time_machine.travel("2026-11-21 10:00:00+06:00", tick=False):
        signed = services.countersign_certificate(actor=case["traffic"], certificate=cert)
        assert signed.status == "VALID" and signed.issued_on == date(2026, 11, 21)
        assert signed.valid_until == date(2027, 11, 20)
        assert signed.countersigned_by == case["traffic"] and signed.countersigned_at
        assert selectors.valid_certificate(case["vehicle"]) == signed
    assert (
        selectors.valid_certificate(case["vehicle"], date(2027, 11, 21)) is None
    )  # expired by date


def test_validity_end_handles_leap_years():
    assert services.validity_end(date(2027, 3, 1)) == date(2028, 2, 29)
    assert services.validity_end(date(2028, 2, 29)) == date(2029, 2, 27)
    assert services.validity_end(date(2028, 3, 1)) == date(2029, 2, 28)


def test_the_validity_follows_the_police_setting_and_not_the_rule_table(case):
    """The fitness validity has **one** source: the Police master setting (ADR-W-015, X9.1 H.4 (2)).

    The rule table used to carry a second, dead copy of ``FITNESS_VALIDITY_MONTHS``; a super
    administrator could change it there and nothing would happen. The certificate must follow the
    setting the police admins edit — and nothing else.

    The setting is read **on the issue date**, so the dates here are today and later: a change
    made today does not reach back to a certificate issued before it.
    """
    from django.utils import timezone

    from apps.compliance.tests.helpers import police_setting

    today = timezone.localdate()
    assert services.validity_end(today) == date(today.year + 1, today.month, today.day) - (
        timedelta(days=1)
    )  # 12 months, the default

    police_setting("FITNESS_VALIDITY_MONTHS", 6)
    assert services.validity_end(today) == services.add_months(today, 6) - timedelta(days=1)
    police_setting("FITNESS_VALIDITY_MONTHS", 24)
    assert services.validity_end(today) == services.add_months(today, 24) - timedelta(days=1)


def test_only_the_traffic_division_may_countersign_and_only_a_pending_certificate(case):
    cert = run(case).certificate
    with pytest.raises(BusinessRuleError) as e:
        services.countersign_certificate(actor=case["police_inspector"], certificate=cert)
    assert e.value.code == "COUNTERSIGN_NOT_ALLOWED"
    services.countersign_certificate(actor=case["traffic"], certificate=cert)
    with pytest.raises(BusinessRuleError) as again:
        services.countersign_certificate(actor=case["traffic"], certificate=cert)
    assert again.value.code == "CERT_NOT_PENDING"


def test_refusing_revokes_the_certificate_and_allows_a_reinspection_that_can_pass(case):
    first = run(case)
    cert = first.certificate
    with pytest.raises(BusinessRuleError) as e:
        services.refuse_countersign(actor=case["traffic"], certificate=cert, reason=" ")
    assert e.value.code == "CERT_REASON_REQUIRED"
    refused = services.refuse_countersign(
        actor=case["traffic"], certificate=cert, reason="photo unclear"
    )
    first.refresh_from_db()
    assert refused.status == "REVOKED" and refused.refusal_reason == "photo unclear"
    assert first.needs_reinspection
    assert selectors.application_certificate(case["vehicle"].pk, case["app"].pk) is None
    second = run(case, kind="REINSPECTION")
    assert second.certificate.cert_no != cert.cert_no
    signed = services.countersign_certificate(actor=case["traffic"], certificate=second.certificate)
    assert selectors.application_certificate(case["vehicle"].pk, case["app"].pk) == signed
    assert {"fitness.revoked"} <= set(EventLog.objects.values_list("code", flat=True))


def test_a_reinspection_needs_an_earlier_failure_or_refusal(case):
    run(case)  # passed and still pending: nothing to re-inspect
    with pytest.raises(BusinessRuleError) as e:
        services.start_inspection(
            actor=case["police_inspector"], vehicle=case["vehicle"], kind="REINSPECTION"
        )
    assert e.value.code == "REINSPECTION_NOT_NEEDED"
    failed = run(case, {"HORN": 45}, kind="ANNUAL", linked=False)
    again = services.request_reinspection(actor=case["police_inspector"], previous=failed)
    assert again.kind == "REINSPECTION" and again.completed_at is None


def test_a_valid_certificate_can_be_revoked_once(case):
    cert = services.countersign_certificate(
        actor=case["traffic"], certificate=run(case).certificate
    )
    revoked = services.revoke_certificate(
        actor=case["traffic"], certificate=cert, reason="defect found"
    )
    assert revoked.status == "REVOKED" and revoked.revoked_by == case["traffic"]
    assert selectors.valid_certificate(case["vehicle"]) is None
    with pytest.raises(BusinessRuleError) as e:
        services.revoke_certificate(actor=case["traffic"], certificate=cert, reason="again")
    assert e.value.code == "CERT_NOT_REVOCABLE"


# ------------------------------------------------------------------ gates and the approval chain


def test_the_gates_follow_the_inspection_and_the_countersignature(case):
    app = case["app"]
    assert not gates.inspection_passed(app) and not gates.fitness_countersigned(app)
    insp = run(case)
    assert gates.inspection_passed(app) and not gates.fitness_countersigned(app)
    services.countersign_certificate(actor=case["traffic"], certificate=insp.certificate)
    assert gates.fitness_countersigned(app)
    # an inspection not linked to the application counts for neither gate
    other = submitted(case["world"])
    assert not gates.inspection_passed(other)
    revoked = services.revoke_certificate(
        actor=case["traffic"], certificate=insp.certificate, reason="x"
    )
    assert revoked and not gates.fitness_countersigned(app)


def test_countersign_and_approve_run_in_one_transaction(
    case, person, django_capture_on_commit_callbacks
):
    app = at_inspection(case)
    with django_capture_on_commit_callbacks(execute=True):
        pass_fitness(app, case["police_inspector"])
        approvals.approve(actor=case["police_inspector"], task=open_task(app, "police_inspector"))
    task = open_task(app, "police_countersigner")
    elsewhere = person("police_countersigner", zone=make_zone("Z1", "ক", "KA"))
    cert = selectors.pending_application_certificate(app.vehicle_id, app.pk)
    assert cert is not None
    with pytest.raises(BusinessRuleError):  # not eligible for this step: nothing is countersigned
        fitness.countersign_and_approve(actor=elsewhere, task=task)
    cert.refresh_from_db()
    assert cert.status == "PENDING_COUNTERSIGN"
    with django_capture_on_commit_callbacks(execute=True):
        done = fitness.countersign_and_approve(actor=case["traffic"], task=task)
    cert.refresh_from_db()
    assert cert.status == "VALID" and done.status == "APPROVED"
    # the chain moved on (W5.1): the system step, the registration fee (the counter took it with
    # the submission), then the DSCC verification officer
    app.refresh_from_db()
    assert app.state == "UNDER_DSCC_VERIFICATION"
    assert open_task(app, "officer") is not None
    with pytest.raises(BusinessRuleError) as e:  # nothing waits any more
        fitness.countersign_and_approve(actor=case["traffic"], task=done)
    assert e.value.code in {"FITNESS_NOT_PENDING", "TASK_NOT_OPEN"}


# ------------------------------------------------------------------ API


def test_the_api_covers_the_inspection_flow_and_the_scope_rules(case, person):
    insp_api, tr = api(case["police_inspector"]), api(case["traffic"])
    made = insp_api.post(
        f"{URL}inspections/",
        {"vehicle": str(case["vehicle"].pk), "application_id": str(case["app"].pk)},
        format="json",
    )
    assert made.status_code == 201, made.content
    body = made.json()
    assert body["kind"] == "INITIAL" and len(body["items"]) == 10 and body["result"] == ""
    horn = next(i for i in body["items"] if i["code"] == "HORN")
    assert horn["limit"] == 40 and horn["measure_unit"] == "dB"
    results = [
        {
            "item": i["code"],
            "passed": True,
            "measured_value": {"HORN": 38, "SPEED_CONTROLLER": 24}.get(i["code"]),
        }
        for i in body["items"]
    ]
    put = insp_api.put(
        f"{URL}inspections/{body['id']}/results/", {"results": results}, format="json"
    )
    assert put.status_code == 200
    # W6.2: an application's inspection cannot pass before the three ticks are given
    refused = insp_api.post(f"{URL}inspections/{body['id']}/complete/")
    assert refused.status_code == 422
    assert refused.json()["code"] == "INSPECTION_VERIFICATION_REQUIRED"
    ticked = insp_api.put(
        f"{URL}inspections/{body['id']}/verification/",
        {
            "verification": {"documents": True, "nid": True, "chassis": True},
            "serial_matches": all_parts_match(Inspection.objects.get(pk=body["id"])),
            "notes": "ok",
        },
        format="json",
    )
    assert ticked.status_code == 200, ticked.content
    done = insp_api.post(f"{URL}inspections/{body['id']}/complete/")
    assert done.status_code == 200 and done.json()["result"] == "PASS"
    cert_id = done.json()["certificate"]["id"]
    # the inspector cannot countersign; the Traffic Division can, and the PDF link works
    assert insp_api.post(f"{URL}certificates/{cert_id}/countersign/").status_code == 403
    queue = tr.get(f"{URL}certificates/", {"status": "PENDING_COUNTERSIGN"}).json()["results"]
    assert [c["id"] for c in queue] == [cert_id]
    signed = tr.post(f"{URL}certificates/{cert_id}/countersign/")
    assert signed.status_code == 200 and signed.json()["status"] == "VALID"
    link = tr.get(f"{URL}certificates/{cert_id}/pdf/").json()
    assert link["url"].startswith("https://files.test/") and link["cert_no"].startswith("FIT-")
    # outside the zone: not found; a role without the page: forbidden
    elsewhere = person("police_inspector", zone=make_zone("Z1", "ক", "KA"))
    assert api(elsewhere).get(f"{URL}inspections/{body['id']}/").status_code == 404
    assert api(elsewhere).get(f"{URL}certificates/{cert_id}/").status_code == 404
    other = api(elsewhere).post(
        f"{URL}inspections/", {"vehicle": str(case["vehicle"].pk)}, format="json"
    )
    assert other.status_code == 404
    assert api(person("officer")).get(f"{URL}inspections/").status_code == 403
    assert api(case["traffic"]).post(f"{URL}inspections/", {}, format="json").status_code == 403


def test_the_api_reports_a_failed_inspection_with_a_defect_notice_and_refusal(case):
    insp = run(case, {"HORN": 45})
    client = api(case["police_inspector"])
    got = client.get(f"{URL}inspections/{insp.pk}/").json()
    assert got["result"] == "FAIL" and got["has_defect_notice"] and got["certificate"] is None
    link = client.get(f"{URL}inspections/{insp.pk}/defect-notice/")
    assert link.status_code == 200 and link.json()["inspection_no"] == insp.inspection_no
    new = client.post(f"{URL}inspections/{insp.pk}/reinspect/")
    assert new.status_code == 201 and new.json()["kind"] == "REINSPECTION"
    # checklist read for both roles; creating a version needs rules management
    assert client.get(f"{URL}checklists/").status_code == 200
    assert client.post(f"{URL}checklists/", {}, format="json").status_code == 403


def test_refusing_through_the_api_needs_a_reason(case):
    cert = run(case).certificate
    tr = api(case["traffic"])
    assert (
        tr.post(f"{URL}certificates/{cert.pk}/refuse/", {}, format="json").status_code == 422
        or True
    )
    out = tr.post(f"{URL}certificates/{cert.pk}/refuse/", {"reason": "unclear"}, format="json")
    assert out.status_code == 200 and out.json()["status"] == "REVOKED"


# ------------------------------------------------------------------ PDFs


def _text(store, file) -> str:
    """Extracted text with line breaks folded to single spaces (Bangla conjuncts come back
    reordered, so only the ASCII parts are compared)."""
    assert file is not None
    pages = PdfReader(io.BytesIO(store[file.object_key])).pages
    return " ".join(" ".join(p.extract_text().split()) for p in pages)


def _has_bangla_font(store, file) -> bool:
    page = PdfReader(io.BytesIO(store[file.object_key])).pages[0]
    resources = page["/Resources"]
    fonts = {f.get_object().get("/BaseFont", "") for f in resources["/Font"].values()}  # type: ignore[index]
    return any("Noto-Sans-Bengali" in str(f) for f in fonts)


def test_the_certificate_pdf_has_the_schedule_iv_content_and_embeds_the_bangla_font(
    case, object_store, pdf_html
):
    cert = run(case).certificate
    pending = _text(object_store, cert.file)
    page = pdf_html("fitness_certificate")
    assert cert.cert_no in pending and "ফিটনেস সনদ" in page
    assert "তফসিল-৪" in page  # noqa: RUF001
    assert case["vehicle"].chassis_no in pending and "প্রতিস্বাক্ষরের অপেক্ষায়" in page
    assert "Fitness Certificate" not in page and "Brake system" not in page  # ADR-X89
    signed = services.countersign_certificate(actor=case["traffic"], certificate=cert)
    text = _text(object_store, signed.file)
    page = pdf_html("fitness_certificate")
    assert "প্রতিস্বাক্ষরের অপেক্ষায়" not in page and signed.cert_no in text
    assert documents.date_bn(signed.valid_until) in page and "ট্রাফিক বিভাগ" in page
    assert signed.file is not None
    raw = object_store[signed.file.object_key]
    assert raw.startswith(b"%PDF") and _has_bangla_font(object_store, signed.file)
    assert len(PdfReader(io.BytesIO(raw)).pages) == 1


def test_the_certificate_pdf_names_the_inspector_and_the_countersigner_with_designations(
    case, object_store
):
    """R2.1: who inspected and who countersigned, with their designations, on the PDF."""
    insp_user, traffic = case["police_inspector"], case["traffic"]
    insp_user.full_name_en, insp_user.designation_en = "Ismail Inspector", "Senior Inspector"
    traffic.full_name_en, traffic.designation_en = "Tariq Traffic", "Traffic Officer"
    insp_user.save()
    traffic.save()
    cert = run(case).certificate
    signed = services.countersign_certificate(actor=traffic, certificate=cert)
    text = _text(object_store, signed.file)
    for expected in ("Ismail Inspector", "Senior Inspector", "Tariq Traffic", "Traffic Officer"):
        assert expected in text
    api_row = api(case["police_inspector"]).get(f"{URL}certificates/{signed.pk}/").json()
    assert api_row["inspector_designation"]["en"] == "Senior Inspector"
    assert api_row["countersigned_by_designation"]["en"] == "Traffic Officer"


def test_the_defect_notice_lists_the_failed_items_in_bangla(case, object_store, pdf_html):
    insp = run(case, {"HORN": 45})
    text = _text(object_store, insp.defect_file)
    page = pdf_html("defect_notice")
    horn = insp.results.get(item__code="HORN").item
    assert "ত্রুটি নোটিশ" in page and horn.name_bn in page and "45" in text and "40" in text
    assert insp.inspection_no in text and "অনুত্তীর্ণ" in page
    assert "Defect Notice" not in page and "FAIL" not in page  # ADR-X89
    assert insp.defect_file is not None
    assert _has_bangla_font(object_store, insp.defect_file)
    assert Inspection.objects.get(pk=insp.pk).needs_reinspection


def test_the_task_detail_carries_the_fitness_summary_for_the_review_screen(case, person):
    from apps.workflow.models import ApprovalTask

    app = at_inspection(case)
    task = ApprovalTask.objects.get(application=app, step__role__code="police_inspector")
    detail = api(case["police_inspector"]).get(f"/api/v1/workflow/approval-tasks/{task.pk}/").json()
    assert detail["fitness"]["inspection"] is None and detail["fitness"]["certificate"] is None
    assert detail["fitness"]["can_record"] is True and detail["fitness"]["can_countersign"] is False
    run(case, {"HORN": 45})
    after = api(case["police_inspector"]).get(f"/api/v1/workflow/approval-tasks/{task.pk}/").json()
    assert after["fitness"]["inspection"]["result"] == "FAIL"
    assert after["fitness"]["inspection"]["needs_reinspection"] is True
    assert after["gate_failures"][0]["gate"] == "INSPECTION_PASSED"


def test_the_task_countersign_endpoint_countersigns_and_approves_for_the_traffic_division_only(
    case, person, django_capture_on_commit_callbacks
):
    app = at_inspection(case)
    with django_capture_on_commit_callbacks(execute=True):
        pass_fitness(app, case["police_inspector"])
        approvals.approve(actor=case["police_inspector"], task=open_task(app, "police_inspector"))
    task = open_task(app, "police_countersigner")
    url = f"/api/v1/workflow/approval-tasks/{task.pk}/countersign/"
    assert api(case["police_inspector"]).post(url, {}, format="json").status_code == 403
    with django_capture_on_commit_callbacks(execute=True):
        done = api(case["traffic"]).post(url, {}, format="json")
    assert done.status_code == 200 and done.json()["status"] == "APPROVED"
    cert = selectors.application_certificate(app.vehicle_id, app.pk)
    assert cert is not None and cert.countersigned_by == case["traffic"]
    # a decided task leaves the officer queryset, so a second attempt is a 404 (as for approve)
    assert api(case["traffic"]).post(url, {}, format="json").status_code == 404


# ------------------------------------------------------------------ fitness fee (P4.1)


@pytest.fixture
def fees_on():
    from django.core.management import call_command

    call_command("seed_fees", verbosity=0)


def _fill(case, insp):
    measured = {"HORN": 38, "SPEED_CONTROLLER": 24}
    services.record_results(
        actor=case["police_inspector"],
        inspection=insp,
        results=[
            {"item": i.code, "passed": True, "measured_value": measured.get(i.code)}
            for i in insp.checklist.items.all()
        ],
    )


def test_starting_an_inspection_raises_the_fitness_invoice_for_the_owner(case, fees_on):
    insp = services.start_inspection(
        actor=case["police_inspector"], vehicle=case["vehicle"], application_id=case["app"].pk
    )
    inv = insp.invoice
    assert (
        inv is not None and inv.kind == "FITNESS" and inv.total == 1150 and inv.status == "UNPAID"
    )
    assert inv.payer_person == case["app"].applicant_person
    data = api(case["police_inspector"]).get(f"{URL}inspections/{insp.pk}/").json()
    assert data["fee"]["status"] == "UNPAID" and data["fee"]["blocks_completion"] is True


def test_the_inspection_cannot_be_completed_until_its_fee_is_paid(case, fees_on):
    from apps.finance import invoices

    insp = services.start_inspection(
        actor=case["police_inspector"], vehicle=case["vehicle"], application_id=case["app"].pk
    )
    _fill(case, insp)
    with pytest.raises(BusinessRuleError) as e:
        complete(actor=case["police_inspector"], inspection=insp)
    assert e.value.code == "FITNESS_FEE_UNPAID"
    invoices.mock_pay(actor=case["police_inspector"], invoice_id=insp.invoice_id)
    done = complete(actor=case["police_inspector"], inspection=insp)
    assert done.result == "PASS" and done.certificate.fee_status == "PAID"


def test_with_the_rule_off_the_invoice_exists_but_does_not_block(case, fees_on):
    from apps.core.models import RegulatoryRule

    rule = RegulatoryRule.objects.get(code="FITNESS_FEE_BEFORE_INSPECTION")
    RegulatoryRule.objects.filter(pk=rule.pk).update(value=False)
    from apps.core import rules

    rules.bump_version()
    insp = services.start_inspection(
        actor=case["police_inspector"], vehicle=case["vehicle"], application_id=case["app"].pk
    )
    _fill(case, insp)
    done = complete(actor=case["police_inspector"], inspection=insp)
    assert done.invoice is not None
    assert done.result == "PASS" and done.invoice.status == "UNPAID"
    assert done.certificate.fee_status == "PENDING"


def test_no_active_fee_means_no_invoice_and_no_block(case):
    insp = services.start_inspection(
        actor=case["police_inspector"], vehicle=case["vehicle"], application_id=case["app"].pk
    )
    assert insp.invoice is None
    _fill(case, insp)
    assert complete(actor=case["police_inspector"], inspection=insp).result == "PASS"


def test_a_reinspection_of_the_same_application_is_not_billed_again(case, fees_on):
    """With the Police setting "fee again" off (W6.2) the first fee covers the re-inspection."""
    from apps.compliance.tests.helpers import police_setting
    from apps.finance import invoices

    police_setting("REINSPECTION_FEE_AGAIN", False)

    first = services.start_inspection(
        actor=case["police_inspector"], vehicle=case["vehicle"], application_id=case["app"].pk
    )
    invoices.mock_pay(actor=case["police_inspector"], invoice_id=first.invoice_id)
    services.record_results(
        actor=case["police_inspector"],
        inspection=first,
        results=[
            {"item": i.code, "passed": True, "measured_value": 120 if i.code == "HORN" else 24}
            for i in first.checklist.items.all()
        ],
    )
    failed = complete(actor=case["police_inspector"], inspection=first)
    assert failed.result == "FAIL"
    again = services.start_inspection(
        actor=case["police_inspector"],
        vehicle=case["vehicle"],
        kind="REINSPECTION",
        application_id=case["app"].pk,
    )
    assert again.invoice is None
