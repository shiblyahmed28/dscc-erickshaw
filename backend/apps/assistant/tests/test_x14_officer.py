# ruff: noqa: F811
"""X14: the officer assistant gives an officer exactly what their portal pages give: each lookup
checks the page's permission and zone scope, and writes one audit row without the typed text."""

from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model

from apps.assistant import engine
from apps.assistant.models import AssistantLog
from apps.citizen.tests.test_clarification import chain, submitted_online  # noqa: F401
from apps.core import pii, settings_store
from apps.core.models import AuditLog
from apps.fleet.tests.factories import make_zone
from apps.iam.enums import ScopeType
from apps.iam.models import UserRole
from apps.licensing.models import Licence
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401
from apps.workflow.tests.test_registration_api import issued  # noqa: F401

from .conftest import api

pytestmark = pytest.mark.django_db
URL = "/api/v1/assistant/officer/message/"
DENIED_EN = "You do not have permission to see this information."
MOBILE = "01812345678"


@pytest.fixture
def records(issued):
    app, reg = issued["app"], issued["reg"]
    person = app.applicant_person
    person.mobile = "+88" + MOBILE
    person.save(update_fields=["mobile"])
    licence = Licence.objects.create(
        holder_person=person,
        kind="DRIVING",
        licence_no="DSCC-DL-2026-000009",
        valid_from=reg.valid_from,
        valid_until=reg.valid_until,
        source_application=app,
    )
    return {"app": app, "reg": reg, "person": person, "licence": licence, "vehicle": reg.vehicle}


@pytest.fixture
def super_admin(person):
    return person("super_admin", scope=ScopeType.ALL)


@pytest.fixture
def bare(django_user_model, grant):
    """A staff user who may use the assistant and open nothing else."""
    user = django_user_model.objects.create_user(
        "bare@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(user, "assistant.use")
    return user


def ask(user, message, lang="en"):
    settings_store.save_current("ASSISTANT_RATE", "10000/min", group="system")
    r = api(user).post(URL, {"message": message, "lang": lang}, format="json")
    assert r.status_code == 200, r.content
    return r.json()


def lookups_of(user):
    return list(AuditLog.objects.filter(entity="assistant.lookup", actor_user=user).order_by("at"))


def queries(records):
    """``{kind of record: (what the officer types, the record's id, its detail link)}``."""
    person, reg, vehicle = records["person"], records["reg"], records["vehicle"]
    return {
        "mobile": (f"whose number is {MOBILE}?", person.pk, "person"),
        "nid": (pii.plain_nid(person), person.pk, "person"),
        "registration": (reg.registration_no, vehicle.pk, "vehicle"),
        "plate": (f"{reg.plate_no_bn} কার?", vehicle.pk, "vehicle"),
        "chassis": (f"chassis {vehicle.chassis_no}", vehicle.pk, "vehicle"),
        "application": (records["app"].application_no, records["app"].pk, "application"),
        "licence": (
            f"licence status {records['licence'].licence_no}",
            records["licence"].pk,
            "licence",
        ),
    }


def test_the_super_admin_finds_every_record_and_each_lookup_is_audited(records, super_admin):
    person = records["person"]
    for name, (message, record_id, kind) in queries(records).items():
        before = len(lookups_of(super_admin))
        body = ask(super_admin, message)
        assert body["intent"] == f"task:officer.find_{kind}", (name, body)
        assert body["links"], (name, body)
        rows = lookups_of(super_admin)[before:]
        assert [r.entity_id for r in rows] == [str(record_id)], name
        assert rows[0].after["record"] == kind and rows[0].after["result"] == "found"
        # the typed text, and so the identifier, is not kept
        assert message not in str(rows[0].after) and MOBILE not in str(rows[0].after)
    card = ask(super_admin, MOBILE)["text"]
    for shown in (person.name_en, pii.plain_nid(person), person.mobile):
        assert shown in card
    assert records["reg"].plate_no_en in card and records["licence"].licence_no in card


def test_a_persons_card_holds_their_vehicles_licences_cases_and_dues(records, super_admin):
    card = ask(super_admin, MOBILE)["text"]
    parts = ("Vehicles owned (1)", "Licences:", "Cases: 0", "Open invoices:", "NID:", "Address:")
    for part in parts:
        assert part in card, (part, card)
    bn = ask(super_admin, MOBILE, "bn")["text"]
    assert "মালিকানার গাড়ি" in bn and "বকেয়া ইনভয়েস" in bn


def test_a_vehicles_card_names_its_owner_driver_and_garage(records, super_admin):
    body = ask(super_admin, f"whose vehicle is {records['reg'].plate_no_en}?")
    for part in ("Owner:", "Drivers:", "Garage:", "Registration:", records["person"].name_en):
        assert part in body["text"], (part, body["text"])
    assert body["links"][0]["path"] == f"/vehicles/{records['vehicle'].pk}"


def test_without_the_page_permission_nothing_is_shown(records, bare):
    secrets = (records["person"].name_en, records["vehicle"].chassis_no)
    for name, (message, record_id, _kind) in queries(records).items():
        body = ask(bare, message)
        assert body["text"] == DENIED_EN, (name, body)
        assert body["links"] == []
        assert not any(s in body["text"] for s in secrets)
        assert not any(r.entity_id == str(record_id) for r in lookups_of(bare)), name
    assert {r.after["result"] for r in lookups_of(bare)} == {"denied"}
    bn = ask(bare, MOBILE, "bn")["text"]
    assert bn == "এই তথ্য দেখার অনুমতি আপনার নেই।"
    assert ask(bare, "find person Karim")["text"] == DENIED_EN


def test_the_assistant_finds_what_the_page_opens_and_nothing_else(records, person, super_admin):
    """Portal parity, record by record, for an officer of another zone and of the same zone."""
    elsewhere = person("officer", zone=make_zone("Z7", "ঘ", "GHA"))
    pages = {
        "registration": f"/api/v1/fleet/vehicles/{records['vehicle'].pk}/profile/",
        "application": f"/api/v1/workflow/applications/{records['app'].pk}/",
        "licence": f"/api/v1/licensing/licences/{records['licence'].pk}/",
    }
    asked = queries(records)
    for officer in (person("officer"), elsewhere, super_admin):
        for name, url in pages.items():
            message, record_id, _kind = asked[name]
            opens = api(officer).get(url).status_code == 200
            body = ask(officer, message)
            found = any(str(record_id) in link["path"] for link in body["links"])
            assert found == opens, (officer.email, name, body)


def test_a_person_is_city_wide_but_their_vehicles_follow_the_zone(records, person):
    elsewhere = person("officer", zone=make_zone("Z7", "ঘ", "GHA"))
    body = ask(elsewhere, MOBILE)
    assert records["person"].name_en in body["text"]
    assert records["reg"].plate_no_en not in body["text"]
    assert "Vehicles owned (0): —; 1 outside your area" in body["text"]
    missing = ask(elsewhere, records["reg"].registration_no)
    assert "no record" in missing["text"] and missing["links"] == []
    assert lookups_of(elsewhere)[-1].after["result"] == "none"


def test_a_name_is_searched_as_the_people_pages_search_it(records, super_admin):
    person = records["person"]
    for message in (f"find person {person.name_en}", f"{person.name_bn} নামের মালিক"):
        body = ask(super_admin, message)
        assert body["intent"] == "task:officer.find_person", (message, body)
        assert body["links"], body
    none = ask(super_admin, "find person Nobodyatall")
    assert "no record" in none["text"]


def test_the_question_bank_still_answers_how_to(super_admin):
    body = ask(super_admin, "how do I search for a person or vehicle")
    assert body["intent"] == "bank:off.search"
    assert lookups_of(super_admin) == []


def test_tasks_and_todays_counts_are_logged_without_an_object(person):
    officer = person("officer")
    ask(officer, "how many open tasks do I have")
    ask(officer, "today's counts")
    rows = [(r.after["query"], r.entity_id) for r in lookups_of(officer)]
    assert rows == [("tasks", "-"), ("today", "-")]


def test_the_officer_engine_never_runs_a_citizen_intent(super_admin):
    assert not set(engine.OfficerEngine.tools) & set(engine.CitizenEngine.tools)
    assert not any(name.startswith("officer.") for name in engine.CitizenEngine.tools)
    assert get_user_model().objects.get(pk=super_admin.pk).user_type == "STAFF"
    assert UserRole.objects.filter(user=super_admin).exists()


def test_what_an_officer_types_is_never_kept(super_admin):
    for message in ("রহিম উদ্দিন কোথায় থাকে", "Karim er address", "find Abdul Karim"):
        ask(super_admin, message)
    assert AssistantLog.objects.count() == 3
    assert set(AssistantLog.objects.values_list("text", flat=True)) == {""}


def test_part_of_a_number_needs_the_vehicle_list_the_whole_number_only_its_page(
    records, django_user_model, grant
):
    user = django_user_model.objects.create_user(
        "traffic@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(user, "assistant.use", "page.enforcement")
    vehicle, reg = records["vehicle"], records["reg"]
    link = f"/vehicles/{vehicle.pk}"

    part = ask(user, vehicle.chassis_no[-6:])
    assert "no vehicle" in part["text"] or "no record" in part["text"], part
    assert records["person"].name_en not in part["text"]
    for whole in (vehicle.chassis_no, reg.registration_no, reg.plate_no_en, reg.plate_no_bn):
        body = ask(user, whole)
        assert records["person"].name_en in body["text"], (whole, body)
        assert body["links"] == [], (link, body)  # no vehicle page link without page.vehicles


def test_words_beside_an_unknown_number_do_not_match_an_owners_name(records, super_admin):
    word = records["person"].name_en.split()[0]
    body = ask(super_admin, f"chassis ABC999888 of {word}")
    assert body["links"] == [] and records["vehicle"].chassis_no not in body["text"], body


def test_without_the_vehicle_pages_an_owner_page_counts_but_lists_nothing(
    records, django_user_model, grant
):
    user = django_user_model.objects.create_user(
        "owners@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(user, "assistant.use", "page.owners")
    body = ask(user, MOBILE)
    assert records["person"].name_en in body["text"]
    assert records["reg"].plate_no_en not in body["text"]
    assert "Cases: you do not have permission" in body["text"]


def test_a_name_lookup_is_audited_with_the_person(records, super_admin):
    ask(super_admin, f"find person {records['person'].name_en}")
    rows = lookups_of(super_admin)
    assert [(r.after["query"], r.entity_id) for r in rows] == [("name", str(records["person"].pk))]


@pytest.mark.parametrize(
    ("lang", "chip"),
    [("bn", "গ-০১-১২৩৪ কার?"), ("en", "Whose vehicle is GA-01-1234?")],
)
def test_the_suggested_lookup_chip_is_run_as_a_vehicle_lookup(super_admin, lang, chip):
    """X14 audit: the officer widget chip (starters.officer) runs as a lookup and is audited."""
    body = ask(super_admin, chip, lang)
    assert body["intent"] != "fallback", body
    assert len(lookups_of(super_admin)) == 1


def test_a_case_number_finds_the_case_for_those_who_may_read_it(records, person, bare, super_admin):
    """B-134: a person's card named the case numbers, and asking one said there is no record."""
    from apps.enforcement.models import EnfCase, EnfOffenceType
    from apps.police.models import PoliceDivision

    offence = EnfOffenceType.objects.create(
        offence_code="B134", title_bn="অতিরিক্ত গতি", title_en="Speeding"
    )
    division = PoliceDivision.objects.create(code="B134", name_bn="লালবাগ", name_en="Lalbagh")
    case = EnfCase.objects.create(
        case_no="CASE-2026-000077",
        offence_type=offence,
        subject_type="VEHICLE",
        subject_id=uuid4(),
        registration=records["reg"],
        police_division=division,
        fine_amount=500,
        filed_by=super_admin,
    )
    body = ask(super_admin, case.case_no)
    assert body["intent"] == "task:officer.find_case", body
    assert "Speeding" in body["text"] and "500" in body["text"]
    assert lookups_of(super_admin)[-1].entity_id == str(case.pk)
    assert "অতিরিক্ত গতি" in ask(super_admin, case.case_no, "bn")["text"]
    assert ask(bare, case.case_no)["text"] == DENIED_EN
    elsewhere = person("officer", zone=make_zone("Z7", "ঘ", "GHA"))
    assert "Speeding" not in ask(elsewhere, case.case_no)["text"]
    assert "no record" in ask(super_admin, "CASE-2026-999999")["text"]
