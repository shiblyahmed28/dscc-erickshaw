"""M4.2: ``/citizen/my-licence-forms/{id}/`` — the driving and garage forms as the app draws them:
the parts asked for, the fields and their words, what is done and what is missing."""

import pytest
from django.core.cache import cache
from django.core.management import call_command

from apps.core import settings_services as setting
from apps.driving.application_form import AddressSection, PersonalSection
from apps.garage.application_form import (
    ChargingSection,
    GarageSection,
    PremisesSection,
    RequestSection,
    SafetySection,
)
from apps.garage.tests.conftest import seeded_geo, ward, zone  # noqa: F401  (fixtures)
from apps.garage.tests.test_x71_garage_application import (
    charging_section,
    premises_section,
    request_section,
)
from apps.workflow.models import Application

from .. import my_licence_form
from .conftest import api
from .test_application import C, citizen, my_file  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db
L = f"{C}licence-applications/"


@pytest.fixture(autouse=True)
def seeds(admin_user, seeded_geo):  # noqa: F811
    cache.clear()
    for cmd in ("seed_rules", "seed_fees", "seed_policies"):
        call_command(cmd, verbosity=0)
    yield admin_user
    cache.clear()


def start(c, kind):
    r = c.post(L, {"type": kind}, format="json")
    assert r.status_code == 201, r.content
    return r.json()["id"]


def form(c, pk):
    r = c.get(f"{C}my-licence-forms/{pk}/")
    assert r.status_code == 200, r.content
    return r.json()


def save(c, pk, **sections):
    r = c.put(f"{L}{pk}/form/", {"sections": sections}, format="json")
    assert r.status_code == 200, r.content


def test_the_fields_drawn_are_those_the_server_reads():
    """A field added to a form must reach the phone, and nothing else is asked for."""
    asked = {
        (part.code, f.code)
        for kind in my_licence_form.FORMS.values()
        for part in kind.parts
        for f in part.fields
    }
    read = {
        "personal": PersonalSection, "address": AddressSection, "request": RequestSection,
        "premises": PremisesSection, "garage": GarageSection, "charging": ChargingSection,
        "safety": SafetySection,
    }  # fmt: skip
    # the pin is one field; the ward follows from it, so the app never overrides it
    known = {(p, f) for p, serializer in read.items() for f in serializer().fields} - {
        ("premises", "lat"), ("premises", "lon"),
        ("premises", "ward_id"), ("premises", "ward_override_reason"),
    }  # fmt: skip
    assert asked == known | {("premises", "location")}


def test_the_driving_form_offers_the_profile_and_ends_complete(citizen, seeds):  # noqa: F811
    setting.change_setting(actor=seeds, key="LICENCE_DOCS_DRIVING_LICENCE", value=["nid_copy"])
    c = api(citizen)
    pk = start(c, "DRIVING_LICENCE")
    body = form(c, pk)
    assert body["bill_id"] is None and body["problem"] is None and not body["can_submit"]
    assert [s["code"] for s in body["sections"]] == ["personal", "address"]
    personal = {i["code"]: i for i in body["sections"][0]["inputs"]}
    assert personal["name_bn"]["value"] == citizen.person.name_bn  # offered, not saved
    assert body["sections"][0]["done"] is False
    assert [o["code"] for o in personal["blood_group"]["options"]][:2] == ["A+", "A-"]

    filled = {k: i["value"] or "রহিম" for k, i in personal.items()}
    save(c, pk, personal={**filled, "mobile": "01711223344", "email": "", "blood_group": "B+"})
    address = {"address": "বাড়ি ১২", "ward": "১১", "thana": "বনানী", "district": "ঢাকা"}
    save(c, pk, address=address)
    body = form(c, pk)
    assert [s["done"] for s in body["sections"]] == [True, False]  # the post code is missing
    save(c, pk, address={**address, "post_code": "১২১৩"})
    body = form(c, pk)
    assert all(s["done"] for s in body["sections"]) and not body["can_submit"]
    slot = next(d for d in body["documents"] if d["key"] == "nid_copy")
    assert slot["required"] and slot["missing"] and slot["name_bn"] == "এনআইডির কপি"
    file = my_file(citizen)
    c.post(f"{L}{pk}/documents/", {"documents": {"nid_copy": [str(file.pk)]}}, format="json")
    body = form(c, pk)
    assert body["can_submit"]
    assert next(d for d in body["documents"] if d["key"] == "nid_copy")["file_ids"] == [
        str(file.pk)
    ]
    detail = c.get(f"{C}my-applications/{pk}/").json()
    assert detail["form"] == "APP" and detail["licence"] and detail["can_withdraw"]
    assert not detail["can_resubmit"]
    r = c.post(f"{L}{pk}/submit/")
    assert r.status_code == 200, r.content
    assert c.get(f"{C}my-licence-forms/{pk}/").status_code == 404  # nothing left to fill
    assert c.get(f"{C}my-applications/{pk}/").json()["form"] == ""


def test_the_papers_and_the_history_of_a_licence_have_their_own_names(citizen, seeds):  # noqa: F811
    """B-159: a medical certificate was "Other", and the free form was "bought"."""
    c = api(citizen)
    pk = start(c, "DRIVING_LICENCE")
    for key in ("medical_certificate", "training_certificate"):
        file = my_file(citizen)
        r = c.post(f"{L}{pk}/documents/", {"documents": {key: [str(file.pk)]}}, format="json")
        assert r.status_code == 200, r.content
    detail = c.get(f"{C}my-applications/{pk}/").json()
    assert [d["name_bn"] for d in detail["documents"]] == ["মেডিকেল সনদ", "প্রশিক্ষণ সনদ"]
    assert [e["title_en"] for e in detail["events"]] == ["Application started", "Form opened"]


def test_every_licence_paper_has_a_name():
    from apps.workflow import required_documents

    assert set(required_documents.all_keys().values()) == set(my_licence_form.DOCUMENT_NAMES)


def test_the_garage_form_follows_the_ticks_after_its_fee(citizen, seeds):  # noqa: F811
    setting.change_setting(actor=seeds, key="LICENCE_DOCS_GARAGE_LICENCE", value=[])
    c = api(citizen)
    pk = start(c, "GARAGE_LICENCE")
    body = form(c, pk)
    assert body["bill_id"] and body["application_no"] == "" and not body["can_submit"]
    from apps.finance import invoices

    invoices.mock_pay(actor=citizen, invoice_id=body["bill_id"])
    body = form(c, pk)
    assert body["bill_id"] is None and body["application_no"]
    assert [s["code"] for s in body["sections"]] == ["request"]
    save(c, pk, request=request_section(wants_garage=False, wants_charging=True))
    body = form(c, pk)
    assert [s["code"] for s in body["sections"]] == ["request", "premises", "charging", "safety"]
    meter = next(i for i in body["sections"][2]["inputs"] if i["code"] == "electricity_meter_no")
    assert meter["required_with"] == "has_electricity_connection"
    save(c, pk, premises=premises_section(), charging=charging_section())
    body = form(c, pk)
    place = next(i for i in body["sections"][1]["inputs"] if i["kind"] == "location")
    assert place["value"]["lat"] == 23.705 and place["value"]["ward_bn"] == "ওয়ার্ড ০৯"
    assert [s["done"] for s in body["sections"]] == [True, True, True, False]


def test_only_the_owner_reads_a_form_and_a_company_form_stays_on_the_portal(
    citizen, make_citizen  # noqa: F811
):  # fmt: skip
    c = api(citizen)
    pk = start(c, "DRIVING_LICENCE")
    assert api(make_citizen()).get(f"{C}my-licence-forms/{pk}/").status_code == 404
    assert c.get(f"{C}my-licence-forms/not-an-id/").status_code == 404
    maker = start(c, "MANUFACTURER_LICENCE")
    Application.objects.filter(pk=maker).update(state="FORM_OPEN")
    assert c.get(f"{C}my-licence-forms/{maker}/").status_code == 404
    assert c.get(f"{C}my-applications/{maker}/").json()["form"] == "PORTAL"
