"""X3.2: the licence application API (citizen own-only, the fee gate over HTTP, staff review).

X7.1 gave the garage application its own form (the module owns it), so the tests that fill a
form send the garage's own sections — the free-form ``{"premises": {"a": 1}}`` the X3.2 tests
used is refused by the module now.
"""

import pytest
from django.core.management import call_command
from rest_framework.test import APIClient

from apps.core import pii
from apps.core import settings_services as setting
from apps.finance import invoices
from apps.iam.enums import ScopeType
from apps.person.tests.factories import make_person
from apps.workflow.enums import LICENCE_TYPES

pytestmark = pytest.mark.django_db
CIT = "/api/v1/citizen/licence-applications/"


def client(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def officer(admin_user, ward):
    """The ward is here because the garage application (the vehicle of these tests) resolves its
    premises pin to a ward."""
    for cmd in ("seed_fees", "seed_policies"):
        call_command(cmd, verbosity=0)
    for t in LICENCE_TYPES:
        setting.change_setting(actor=admin_user, key=f"LICENCE_DOCS_{t}", value=[])
    return admin_user


@pytest.fixture
def citizen(officer, django_user_model):
    person = make_person(
        officer, name_bn="রুবিনা ইয়াসমিন", name_en="RUBINA YASMIN", mobile="01911002233"
    )
    return django_user_model.objects.create_user(
        "rubina@example.com", None, user_type="CITIZEN", person=person
    )


def garage_form():
    """The garage module's own sections (the form the applicant sends)."""
    from apps.garage.tests import test_x71_garage_application as g

    return g.garage_form()


def test_a_citizen_starts_a_garage_licence_and_sees_the_fee_first(officer, citizen):
    c = client(citizen)
    resp = c.post(CIT, {"type": "GARAGE_LICENCE"}, format="json")
    assert resp.status_code == 201, resp.content
    body = resp.json()
    assert body["state"] == "APP_FEE_DUE" and body["form_open"] is False
    assert body["invoices"][0]["codes"] == ["GAR_APP"] and body["invoices"][0]["status"] == "UNPAID"
    assert body["state_label"]["bn"] == "আবেদন ফি বাকি"
    app_id = body["id"]
    refused = c.put(f"{CIT}{app_id}/form/", {"sections": {"premises": {"a": 1}}}, format="json")
    assert refused.status_code == 422 and refused.json()["code"] == "LICENCE_FORM_CLOSED"
    assert c.post(f"{CIT}{app_id}/submit/").json()["code"] == "LICENCE_FORM_CLOSED"
    invoices.mock_pay(actor=officer, invoice_id=body["invoices"][0]["id"])
    opened = c.get(f"{CIT}{app_id}/").json()
    assert opened["state"] == "FORM_OPEN" and opened["application_no"].startswith("GLA-")
    saved = c.put(f"{CIT}{app_id}/form/", {"sections": garage_form()}, format="json")
    assert saved.status_code == 200, saved.content
    assert saved.json()["sections"]["request"]["wants_garage"] is True
    done = c.post(f"{CIT}{app_id}/submit/")
    assert done.status_code == 200 and done.json()["state"] == "UNDER_VERIFICATION"
    assert [a["id"] for a in c.get(CIT).json()] == [app_id]


def test_another_citizens_application_is_a_neutral_404(officer, citizen, django_user_model):
    mine = client(citizen).post(CIT, {"type": "DRIVING_LICENCE"}, format="json").json()["id"]
    other = django_user_model.objects.create_user(
        "other@example.com", None, user_type="CITIZEN", person=make_person(officer)
    )
    c = client(other)
    gone = c.get(f"{CIT}{mine}/")
    missing = c.get(f"{CIT}00000000-0000-0000-0000-000000000000/")
    assert gone.status_code == missing.status_code == 404
    assert c.post(f"{CIT}{mine}/withdraw/", {"reason": "x"}, format="json").status_code == 404
    assert c.get(f"{CIT}abc/").status_code == 404
    assert c.get(CIT).json() == []


def test_a_citizen_without_a_profile_cannot_start_one(officer, django_user_model):
    bare = django_user_model.objects.create_user("bare@example.com", None, user_type="CITIZEN")
    resp = client(bare).post(CIT, {"type": "DRIVING_LICENCE"}, format="json")
    assert resp.status_code == 422 and resp.json()["code"] == "PROFILE_INCOMPLETE"


def test_a_citizen_withdraws_and_the_fee_is_cancelled(officer, citizen):
    c = client(citizen)
    app = c.post(CIT, {"type": "GARAGE_LICENCE"}, format="json").json()
    body = c.post(f"{CIT}{app['id']}/withdraw/", {"reason": "not now"}, format="json").json()
    assert body["state"] == "WITHDRAWN" and body["invoices"][0]["status"] == "CANCELLED"


def test_staff_review_shows_the_applicant_in_full_and_the_open_task(
    officer, citizen, grant, django_user_model
):
    c = client(citizen)
    app = c.post(CIT, {"type": "GARAGE_LICENCE"}, format="json").json()
    invoices.mock_pay(actor=officer, invoice_id=app["invoices"][0]["id"])
    c.put(f"{CIT}{app['id']}/form/", {"sections": garage_form()}, format="json")
    c.post(f"{CIT}{app['id']}/submit/")
    url = f"/api/v1/workflow/licence-applications/{app['id']}/"
    body = client(officer).get(url).json()
    assert body["applicant"]["nid"] == pii.plain_nid(citizen.person)  # in full (ADR-X01)
    assert body["applicant"]["mobile"] == "01911002233"
    assert body["task"]["step_en"] == "Verification" and body["state"] == "UNDER_VERIFICATION"
    assert [h["state"] for h in body["history"]][:2] == ["FORM_OPEN", "SUBMITTED"]
    # a zone-scoped officer: a licence application has no zone, so it is out of scope (fails
    # closed); a citizen never reaches the staff route
    scoped = django_user_model.objects.create_user("zone@dscc.local", "pw", user_type="STAFF")
    from apps.geo.models import OpZone

    zone = OpZone.objects.create(
        code="ZX", area_code_bn="খ", area_code_en="KB", name_bn="অঞ্চল", name_en="Zone X",
        colour_name_bn="লাল", colour_name_en="Red", colour_hex="#C0392B",
    )  # fmt: skip
    grant(scoped, "page.applications", scope_type=ScopeType.OP_ZONE, scope_ids=[zone.pk])
    assert client(scoped).get(url).status_code == 404
    assert client(citizen).get(url).status_code == 403


# ------------------------------------------------------------------ review fixes (X3.2 ★)


def test_licence_applications_stay_out_of_the_registration_list(officer, citizen):
    c = client(citizen)
    c.post(CIT, {"type": "DRIVING_LICENCE"}, format="json")
    assert c.get("/api/v1/citizen/applications/").json() == [] or all(
        a["type"] not in LICENCE_TYPES for a in c.get("/api/v1/citizen/applications/").json()
    )


def test_a_citizen_cannot_start_a_model_approval_yet(officer, citizen):
    # X5.1 opened the manufacturer licence to citizens (apps/manufacturing/tests)
    c = client(citizen)
    model = c.post(CIT, {"type": "MODEL_APPROVAL"}, format="json")
    assert model.status_code == 400  # from the manufacturer portal (X5)
    assert c.get(CIT).json() == []  # nothing was made, nothing to pay


def test_unsubmitted_licence_applications_are_the_applicants_alone(officer, citizen):
    app = client(citizen).post(CIT, {"type": "GARAGE_LICENCE"}, format="json").json()
    url = f"/api/v1/workflow/licence-applications/{app['id']}/"
    assert client(officer).get(url).status_code == 404  # fee due: not in review
    invoices.mock_pay(actor=officer, invoice_id=app["invoices"][0]["id"])
    assert client(officer).get(url).status_code == 404  # form open: still the applicant's
    client(citizen).put(f"{CIT}{app['id']}/form/", {"sections": garage_form()}, format="json")
    client(citizen).post(f"{CIT}{app['id']}/submit/")
    assert client(officer).get(url).status_code == 200
