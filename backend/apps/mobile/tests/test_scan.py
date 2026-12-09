# ruff: noqa: F811
"""M1.2: ``POST /mobile/scan/``: the QR forms, who may ask, what each answer holds and logs."""

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.fleet import qr_services
from apps.fleet.models import QrToken
from apps.fleet.tests.factories import make_zone
from apps.iam.enums import ScopeType
from apps.ops.models import FieldScan, QrResolution
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401
from apps.workflow.tests.test_registration_api import issued  # noqa: F401  (fixture)

from .. import scan

pytestmark = pytest.mark.django_db
SCAN = "/api/v1/mobile/scan/"


def api(user=None) -> APIClient:
    c = APIClient()
    if user is not None:
        c.force_authenticate(user)
    return c


@pytest.fixture(autouse=True)
def _clear_throttle():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(autouse=True)
def _rules(db):
    """The rules and calendar the workflow's issued registration needs."""
    call_command("seed_rules", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)


@pytest.fixture
def plate(issued):
    return QrToken.objects.get(registration=issued["reg"])


@pytest.mark.parametrize(
    "text",
    [
        "{token}",
        "  {token}\n",
        "http://localhost:8080/q/{token}",
        "http://192.168.1.5:8090/officer/q/{token}",
        "https://spectrumbd.net/erickshaw/officer/q/{token}",
        "https://spectrumbd.net/erickshaw/officer/q/{token}/?from=print",
    ],
)
def test_the_token_is_found_in_every_form_a_qr_takes(text):
    token = "Test-QR_0000-1111_AAAA"

    assert scan.token_of(text.format(token=token)) == token


@pytest.mark.parametrize(
    "text", ["", "https://example.com/menu", "hello world", "x/q/", "a" * 33, "/q/ab;cd1234"]
)
def test_other_codes_are_not_tokens(text):
    assert scan.token_of(text) is None


def test_a_plate_answers_with_its_header_and_logs_both_tables(issued, person, plate):
    reg, officer = issued["reg"], person("officer")

    out = api(officer).post(
        SCAN, {"qr": f"https://spectrumbd.net/erickshaw/officer/q/{plate.token}"}, format="json"
    )

    assert out.status_code == 200, out.content
    assert out.json() == {
        "target_type": "VEHICLE",
        "target_id": str(reg.vehicle_id),
        "summary": {
            "title_bn": reg.plate_no_bn,
            "title_en": reg.plate_no_en,
            "subtitle_bn": reg.registration_no,
            "subtitle_en": reg.registration_no,
            "status": {
                "code": "ACTIVE",
                "label_bn": "সচল",
                "label_en": "Active",
                "colour": "green",
            },
        },
    }
    row = QrResolution.objects.get()
    assert (row.user, row.token, row.result, row.target_type) == (
        officer,
        plate.token,
        "OK",
        "VEHICLE",
    )
    seen = FieldScan.objects.get()
    assert seen.source == "FIELD_APP" and seen.scanned_by == officer
    assert seen.registration == reg


def test_a_plate_outside_the_officers_view_shows_its_number_only(issued, person, plate):
    elsewhere = person("officer", zone=make_zone("Z7", "ঘ", "GHA"))

    out = api(elsewhere).post(SCAN, {"qr": plate.token}, format="json")

    summary = out.json()["summary"]
    assert summary["title_en"] == issued["reg"].plate_no_en
    assert summary["subtitle_en"] == "" and summary["status"] is None
    assert issued["reg"].registration_no not in out.content.decode()


def test_a_police_officer_gets_the_plate_to_file_a_case(issued, person, plate):
    police = person("police_inspector", scope=ScopeType.ALL)

    out = api(police).post(SCAN, {"qr": plate.token}, format="json")

    assert out.status_code == 200
    assert out.json()["summary"]["title_bn"] == issued["reg"].plate_no_bn


def test_an_owner_card_names_the_owner(issued, person):
    owner = issued["reg"].owner_person
    officer = person("officer")
    card = qr_services.owner_token(actor=officer, person_id=owner.pk)

    out = api(officer).post(SCAN, {"qr": card.token}, format="json").json()

    assert out["target_type"] == "OWNER" and out["target_id"] == str(owner.pk)
    assert out["summary"]["title_bn"] == owner.name_bn
    assert not FieldScan.objects.exists()  # a card is not a vehicle seen on the road


def test_a_revoked_plate_is_410_and_still_logged(issued, person, plate):
    QrToken.objects.filter(pk=plate.pk).update(revoked_at=timezone.now())

    out = api(person("officer")).post(SCAN, {"qr": plate.token}, format="json")

    assert out.status_code == 410 and out.json()["code"] == "REVOKED_QR"
    assert issued["reg"].plate_no_en not in out.content.decode()
    assert QrResolution.objects.get().result == "NOT_FOUND"
    assert FieldScan.objects.get().result == "REVOKED_QR"


def test_an_unknown_token_is_404_and_a_foreign_code_is_400(person, issued):
    officer = person("officer")

    unknown = api(officer).post(SCAN, {"qr": "nosuchtoken12345678"}, format="json")
    foreign = api(officer).post(SCAN, {"qr": "https://example.com/menu"}, format="json")

    assert unknown.status_code == 404 and unknown.json()["code"] == "UNKNOWN_QR"
    assert foreign.status_code == 400 and foreign.json()["code"] == "BAD_QR"
    assert QrResolution.objects.count() == 1
    assert FieldScan.objects.get().result == "UNKNOWN_QR"


def test_only_staff_who_may_open_profiles_by_qr_can_ask(person, plate, django_user_model):
    citizen = django_user_model.objects.create_user(
        "scan-citizen@example.com", "pw-12345-test", user_type="CITIZEN"
    )
    without = person("finance_officer")

    assert api().post(SCAN, {"qr": plate.token}, format="json").status_code in (401, 403)
    assert api(citizen).post(SCAN, {"qr": plate.token}, format="json").status_code == 403
    assert api(without).post(SCAN, {"qr": plate.token}, format="json").status_code == 403
    assert not FieldScan.objects.exists() and not QrResolution.objects.exists()


def test_a_script_is_slowed_down(person, issued):
    officer = person("officer")
    codes = [
        api(officer).post(SCAN, {"qr": "nosuchtoken12345678"}, format="json").status_code
        for _ in range(61)
    ]

    assert codes[:60] == [404] * 60 and codes[60] == 429
