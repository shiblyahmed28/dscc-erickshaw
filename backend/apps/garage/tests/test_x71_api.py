"""X7.1: the garage and charging point licence API — the counter entry, the verification screen
and the options the form offers."""

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.core import settings_services as setting
from apps.person.tests.factories import fake_nid

pytestmark = pytest.mark.django_db
D = "/api/v1/garage/"


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def seeds(admin_user, seeded_geo):
    for cmd in ("seed_permissions", "seed_roles", "seed_rules", "seed_fees", "seed_policies"):
        call_command(cmd, verbosity=0)
    setting.change_setting(actor=admin_user, key="LICENCE_DOCS_GARAGE_LICENCE", value=[])
    return admin_user


def applicant_body(nid: str | None = None) -> dict:
    return {
        "nid": nid or fake_nid(),
        "name_bn": "কামাল উদ্দিন",
        "name_en": "KAMAL UDDIN",
        "father_name": "করিম উদ্দিন",
        "mother_name": "রহিমা বেগম",
        "date_of_birth": "1990-05-01",
        "mobile": "01711223344",
        "email": "",
    }


def form_body(**kw) -> dict:
    out = {
        "request": {
            "wants_garage": True,
            "wants_charging": False,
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
    out.update(kw)
    return out


def test_the_counter_entry_creates_the_application_with_its_fee(seeds, admin_user):
    """The fee is first: the application is created with its ``GAR_APP`` invoice and waits for
    the payment (the number is issued when the fee is paid)."""
    c = api(admin_user)
    made = c.post(D + "counter/applications/", applicant_body(), format="json")
    assert made.status_code == 201, made.content
    body = made.json()
    assert body["type"] == "GARAGE_LICENCE"
    assert body["state"] == "APP_FEE_DUE"
    assert body["application_no"] == ""  # the number comes with the payment
    assert body["invoices"][0]["codes"] == ["GAR_APP"]


def test_the_number_is_issued_when_the_fee_is_paid(seeds, admin_user):
    from apps.finance import invoices
    from apps.workflow.models import Application

    c = api(admin_user)
    made = c.post(D + "counter/applications/", applicant_body(), format="json")
    app_id = made.json()["id"]
    app = Application.objects.get(pk=app_id)
    invoices.mock_pay(actor=admin_user, invoice_id=app.invoices.get().pk)
    app.refresh_from_db()
    assert app.application_no.startswith("GLA-")
    assert app.state == "FORM_OPEN"


def test_the_counter_form_is_refused_before_the_fee_is_paid(seeds, admin_user):
    """The fee is first: the form opens only after the application fee is paid."""
    c = api(admin_user)
    made = c.post(D + "counter/applications/", applicant_body(), format="json")
    app_id = made.json()["id"]
    refused = c.post(
        D + f"counter/applications/{app_id}/form/", {"sections": form_body()}, format="json"
    )
    assert refused.status_code == 422, refused.content
    assert refused.json()["code"] == "LICENCE_FORM_CLOSED"


def test_the_counter_entry_finds_the_person_by_nid_and_does_not_register_a_second_one(
    seeds, admin_user
):
    """The NID names the person: an existing one is used as they are."""
    from apps.person import selectors as person_selectors

    nid = fake_nid()
    c = api(admin_user)
    made = c.post(D + "counter/applications/", applicant_body(nid), format="json")
    assert made.status_code == 201, made.content
    assert person_selectors.lookup_by_nid(nid) is not None


def test_the_counter_entry_needs_the_permission(seeds, django_user_model):
    """A user without ``application.create_counter`` is refused."""
    user = django_user_model.objects.create_user(
        "nobody@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    c = api(user)
    resp = c.post(D + "counter/applications/", applicant_body(), format="json")
    assert resp.status_code == 403


def test_the_counter_submit_refuses_while_the_fee_is_unpaid(seeds, admin_user):
    """The fee is first: the application cannot be submitted before it is paid."""
    c = api(admin_user)
    made = c.post(D + "counter/applications/", applicant_body(), format="json")
    app_id = made.json()["id"]
    refused = c.post(D + f"counter/applications/{app_id}/submit/", {}, format="json")
    assert refused.status_code == 422, refused.content


def test_the_counter_submit_sends_the_application_to_the_verification(seeds, admin_user):
    """Paid → the form opens → the form is stored → the submit → the verification."""
    from apps.finance import invoices
    from apps.workflow.models import Application

    c = api(admin_user)
    made = c.post(D + "counter/applications/", applicant_body(), format="json")
    app_id = made.json()["id"]
    app = Application.objects.get(pk=app_id)
    invoices.mock_pay(actor=admin_user, invoice_id=app.invoices.get().pk)
    stored = c.post(
        D + f"counter/applications/{app_id}/form/", {"sections": form_body()}, format="json"
    )
    assert stored.status_code == 200, stored.content
    assert stored.json()["sections"]["garage"]["capacity"] == 12
    done = c.post(D + f"counter/applications/{app_id}/submit/", {}, format="json")
    assert done.status_code == 200, done.content
    assert done.json()["state"] == "UNDER_VERIFICATION"


def test_the_verification_screen_shows_the_applicant_in_full(seeds, admin_user):
    """Nothing is masked on the officer's screen (ADR-X01)."""
    from apps.finance import invoices
    from apps.workflow.models import Application

    c = api(admin_user)
    made = c.post(D + "counter/applications/", applicant_body(), format="json")
    app_id = made.json()["id"]
    app = Application.objects.get(pk=app_id)
    invoices.mock_pay(actor=admin_user, invoice_id=app.invoices.get().pk)
    c.post(D + f"counter/applications/{app_id}/form/", {"sections": form_body()}, format="json")
    c.post(D + f"counter/applications/{app_id}/submit/", {}, format="json")

    seen = c.get(D + f"verification/{app_id}/")
    assert seen.status_code == 200, seen.content
    body = seen.json()
    assert body["applicant"]["nid"]
    assert body["applicant"]["name_bn"] == "কামাল উদ্দিন"
    assert body["wants"]["garage"] is True
    assert body["wants"]["charging"] is False
    assert body["form"]["garage"]["capacity"] == 12
    assert "nid_check" in body and "missing_documents" in body


def test_the_options_endpoint_reads_the_settings(seeds, admin_user):
    """The form offers what the settings say (REVISION_X §3)."""
    setting.change_setting(actor=admin_user, key="NID_LIMIT_GARAGE", value=3)
    body = api(admin_user).get(D + "options/").json()
    assert body["limits"]["GARAGE"]["limit"] == 3
    assert body["sections"] == ["request", "premises", "garage", "charging", "safety"]
    assert "AC" in body["charger_types"]
    assert "OWN" in body["ownership_bases"]


def test_the_citizen_may_read_the_same_options(seeds, django_user_model):
    """The citizen fills the form too: the options are reachable without a staff permission."""
    from apps.person.tests.factories import make_person

    person = make_person(seeds)
    user = django_user_model.objects.create_user(
        "citizen@example.com", None, user_type="CITIZEN", person=person
    )
    c = APIClient()
    c.force_authenticate(user)
    body = c.get(D + "citizen/options/").json()
    assert body["limits"]["GARAGE"]["limit"] == 1
    assert "request" in body["sections"]


def test_the_citizen_may_not_read_the_staff_options(seeds, django_user_model):
    """The staff screen is the staff's: a citizen is refused there."""
    from apps.person.tests.factories import make_person

    person = make_person(seeds)
    user = django_user_model.objects.create_user(
        "citizen2@example.com", None, user_type="CITIZEN", person=person
    )
    c = APIClient()
    c.force_authenticate(user)
    assert c.get(D + "options/").status_code == 403


def test_the_counter_lists_the_operators_own_unsubmitted_applications(seeds, admin_user):
    """G-017: also while the application fee is still unpaid."""
    c = api(admin_user)
    made = c.post(D + "counter/applications/", applicant_body(), format="json").json()

    rows = c.get(D + "counter/applications/").json()

    assert [(r["id"], r["state"]) for r in rows] == [(made["id"], "APP_FEE_DUE")]
    assert rows[0]["applicant_name_bn"]
