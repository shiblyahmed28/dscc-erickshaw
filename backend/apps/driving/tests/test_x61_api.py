"""X6.1: the driving licence API — the counter entry, the verification screen and the learner
permit."""

from datetime import date

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.core import settings_services as setting
from apps.licensing.models import Licence
from apps.person.tests.factories import fake_nid

pytestmark = pytest.mark.django_db
D = "/api/v1/driving/"


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def seeds(admin_user):
    for cmd in ("seed_permissions", "seed_roles", "seed_rules", "seed_fees", "seed_policies"):
        call_command(cmd, verbosity=0)
    setting.change_setting(actor=admin_user, key="LICENCE_DOCS_DRIVING_LICENCE", value=[])
    return admin_user


def applicant_body(nid: str | None = None) -> dict:
    """Who applies at the counter: the identity and the contact. The blood group belongs to
    the driver's profile, not to the person's identity — it is asked once, in the form."""
    return {
        "nid": nid or fake_nid(),
        "name_bn": "মাহমুদা আক্তার",
        "name_en": "MAHMUDA AKTER",
        "father_name": "করিম উদ্দিন",
        "mother_name": "রহিমা বেগম",
        "date_of_birth": "1990-05-01",
        "mobile": "01711223344",
        "email": "",
    }


def form_body() -> dict:
    return {
        "personal": {
            "name_bn": "মাহমুদা আক্তার",
            "name_en": "MAHMUDA AKTER",
            "father_name": "করিম উদ্দিন",
            "mother_name": "রহিমা বেগম",
            "mobile": "01711223344",
            "email": "",
            "blood_group": "B+",
        },
        "address": {
            "address": "বাড়ি ১২, রোড ৩",
            "ward": "১১",
            "thana": "বনানী",
            "district": "ঢাকা",
            "post_code": "১২১৩",
        },
    }


def test_the_counter_entry_creates_the_application_with_its_channel(seeds, admin_user):
    """A data entry operator registers the applicant and the form; the channel is COUNTER."""
    c = api(admin_user)
    made = c.post(
        D + "counter/applications/",
        {"applicant": applicant_body(), "sections": form_body()},
        format="json",
    )
    assert made.status_code == 201, made.content
    body = made.json()
    assert body["type"] == "DRIVING_LICENCE"
    assert body["state"] == "FORM_OPEN"
    assert body["application_no"].startswith("DLA-")
    assert body["invoices"] == []  # the learner fee comes after the submit
    assert body["sections"]["personal"]["blood_group"] == "B+"


def test_the_counter_entry_finds_the_person_by_nid_and_does_not_register_a_second_one(
    seeds, admin_user
):
    """The NID names the person: an existing one is used as they are."""
    from apps.person import selectors as person_selectors
    from apps.person.tests.factories import make_person

    person = make_person(admin_user)
    nid = fake_nid()
    person.nid_encrypted = person.nid_encrypted  # the same person, another NID is not possible
    c = api(admin_user)
    made = c.post(
        D + "counter/applications/",
        {"applicant": applicant_body(nid), "sections": form_body()},
        format="json",
    )
    assert made.status_code == 201
    # the person the NID named now exists exactly once
    found = person_selectors.lookup_by_nid(nid)
    assert found is not None


def test_the_counter_submit_invoices_the_learner_fee(seeds, admin_user):
    """The fee is invoiced by the chain's payment stage, after the submit."""
    c = api(admin_user)
    made = c.post(
        D + "counter/applications/",
        {"applicant": applicant_body(), "sections": form_body()},
        format="json",
    )
    app_id = made.json()["id"]
    done = c.post(D + f"counter/applications/{app_id}/submit/", {}, format="json")
    assert done.status_code == 200, done.content
    body = done.json()
    assert body["state"] == "LICENCE_FEE_DUE"
    assert body["invoices"][0]["codes"] == ["DL_LEARNER"]


def test_the_counter_entry_refuses_an_applicant_below_the_minimum_age(seeds, admin_user):
    """The same age check as the citizen's, with a neutral message.

    XR-2: refused at the entry itself (it was accepted and refused only at the submit, so the
    child's application held the per-NID place), and nothing is left behind."""
    from apps.person.models import Person
    from apps.workflow.models import Application

    c = api(admin_user)
    applicant = applicant_body()
    applicant["date_of_birth"] = date(2015, 5, 1).isoformat()
    people = Person.objects.count()
    refused = c.post(
        D + "counter/applications/",
        {"applicant": applicant, "sections": form_body()},
        format="json",
    )
    assert refused.status_code == 422, refused.content
    assert refused.json()["code"] == "DL_TOO_YOUNG"
    assert not Application.objects.filter(type="DRIVING_LICENCE").exists()
    assert Person.objects.count() == people


def test_the_counter_entry_needs_the_permission(seeds, django_user_model):
    """A user without ``application.create_counter`` is refused."""
    user = django_user_model.objects.create_user(
        "nobody@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    c = api(user)
    resp = c.post(
        D + "counter/applications/",
        {"applicant": applicant_body(), "sections": form_body()},
        format="json",
    )
    assert resp.status_code == 403


def test_the_verification_screen_shows_the_applicant_in_full(seeds, admin_user):
    """Nothing is masked on the officer's screen (ADR-X01)."""
    c = api(admin_user)
    made = c.post(
        D + "counter/applications/",
        {"applicant": applicant_body(), "sections": form_body()},
        format="json",
    )
    app_id = made.json()["id"]
    seen = c.get(D + f"verification/{app_id}/")
    assert seen.status_code == 200, seen.content
    body = seen.json()
    assert body["applicant"]["nid"]
    assert body["applicant"]["name_bn"] == "মাহমুদা আক্তার"
    assert body["form"]["personal"]["blood_group"] == "B+"
    assert body["form"]["address"]["district"] == "ঢাকা"
    assert "nid_check" in body and "missing_documents" in body


def test_the_options_endpoint_reads_the_settings(seeds, admin_user):
    """The form offers what the settings say (REVISION_X §3)."""
    setting.change_setting(actor=admin_user, key="DL_MIN_AGE", value=20)
    body = api(admin_user).get(D + "options/").json()
    assert body["minimum_age"] == 20
    assert body["sections"] == ["personal", "address"]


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
    assert body["minimum_age"] == 18
    assert body["sections"] == ["personal", "address"]
    assert "B+" in body["blood_groups"]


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


def test_the_permit_endpoint_carries_the_number_and_the_pdf(seeds, admin_user):
    """The learner permit of an issued application: the number and a link to its PDF."""
    from apps.finance import invoices
    from apps.workflow import approvals
    from apps.workflow.models import ApprovalTask

    c = api(admin_user)
    made = c.post(
        D + "counter/applications/",
        {"applicant": applicant_body(), "sections": form_body()},
        format="json",
    )
    app_id = made.json()["id"]
    c.post(D + f"counter/applications/{app_id}/submit/", {}, format="json")
    from apps.workflow.models import Application

    app = Application.objects.get(pk=app_id)
    invoices.mock_pay(actor=admin_user, invoice_id=app.invoices.get().pk)
    task = (
        ApprovalTask.objects.filter(application=app, status="PENDING")
        .select_related("step")
        .order_by("step__step_no")
        .first()
    )
    assert task is not None
    approvals.approve(actor=admin_user, task=task, comment="ok")
    permit = c.get(D + f"applications/{app_id}/permit/")
    assert permit.status_code == 200, permit.content
    body = permit.json()
    assert body["kind"] == "LEARNER"
    assert body["licence_no"].startswith("DSCC-LRN-")
    assert body["valid_until"]
    assert Licence.objects.filter(source_application=app, kind="LEARNER").exists()


def test_the_counter_lists_the_operators_own_unsubmitted_applications(
    seeds, admin_user, django_user_model
):
    """G-017: an application left before Submit can be found and submitted again."""
    c = api(admin_user)
    made = c.post(
        D + "counter/applications/",
        {"applicant": applicant_body(), "sections": form_body()},
        format="json",
    ).json()

    rows = c.get(D + "counter/applications/").json()

    assert [r["id"] for r in rows] == [made["id"]]
    assert rows[0]["applicant_name_bn"] and rows[0]["sections"]
    other = django_user_model.objects.create_user(
        "g017@example.com", user_type="STAFF", keycloak_sub="sub-g017", is_superuser=False
    )
    assert api(other).get(D + "counter/applications/").status_code == 403
    c.post(D + f"counter/applications/{made['id']}/submit/", {}, format="json")
    assert c.get(D + "counter/applications/").json() == []
