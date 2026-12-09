# ruff: noqa: F811
"""M2.1: filing a case from the officer app: offences, who pays, once per key, photos."""

from datetime import timedelta

import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.enforcement.models import EnfCase, EnfEvidence
from apps.iam.enums import ScopeType
from apps.licensing.models import Licence
from apps.police.models import PoliceDivision
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401
from apps.workflow.tests.test_registration_api import issued  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db
M = "/api/v1/mobile/"
# the smallest file the upload check accepts as a JPEG
JPEG = bytes.fromhex("ffd8ffe000104a46494600010100000100010000ffd9")


@pytest.fixture(autouse=True)
def _seeds(db, masters):
    cache.clear()
    for command in ("seed_rules", "seed_fees", "seed_police", "seed_settings", "seed_offences"):
        call_command(command, verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def inspector(person):
    return person("police_inspector", scope=ScopeType.ALL)


def division():
    return PoliceDivision.objects.get(code="WARI")


def photo(name="a.jpg"):
    return SimpleUploadedFile(name, JPEG, content_type="image/jpeg")


def form(kind, pk, *, codes=("R19-OVERSPEED",), photos=0, place="গুলিস্তান"):
    data = {
        "profile_type": kind,
        "profile_id": str(pk),
        "offence_codes": list(codes),
        "police_division_id": str(division().pk),
        "place": place,
    }
    if photos:
        data["photos"] = [photo(f"{i}.jpg") for i in range(photos)]
    return data


def send(user, data, key="key-1"):
    return api(user).post(f"{M}cases/", data, format="multipart", HTTP_IDEMPOTENCY_KEY=key)


def preview(user, kind, pk, codes=("R19-OVERSPEED",)):
    return api(user).post(
        f"{M}cases/preview/",
        {"profile_type": kind, "profile_id": str(pk), "offence_codes": list(codes)},
        format="json",
    )


def test_offences_and_amounts_come_from_the_server(inspector):
    body = api(inspector).get(f"{M}offences/").json()

    speeding = next(o for o in body["offences"] if o["offence_code"] == "R19-OVERSPEED")
    assert speeding["title_bn"] and float(speeding["fine_amount"]) > 0
    assert str(division().pk) in [d["id"] for d in body["divisions"]]


def test_a_vehicle_case_is_billed_to_the_owner(issued, inspector):
    reg = issued["reg"]

    out = preview(inspector, "vehicle", reg.vehicle_id)

    assert out.status_code == 200, out.content
    body = out.json()
    assert body["payer"]["name_bn"] == reg.owner_person.name_bn
    assert body["payer_role"] == "OWNER"
    assert body["total"] == body["lines"][0]["payable"]
    assert EnfCase.objects.count() == 0


def test_a_licence_case_is_billed_to_the_driver(issued, inspector):
    holder = issued["reg"].owner_person
    licence = Licence.objects.create(
        kind="DRIVING",
        licence_no="DL-TEST-0002",
        holder_person=holder,
        valid_from=timezone.localdate(),
        valid_until=timezone.localdate() + timedelta(days=365),
    )

    body = preview(inspector, "licence", licence.pk).json()

    assert body["payer"]["name_bn"] == holder.name_bn
    assert body["payer_role"] == "DRIVER"


def test_filing_makes_the_cases_with_photos_and_the_profile_warns(issued, inspector, person):
    reg = issued["reg"]

    out = send(inspector, form("vehicle", reg.vehicle_id, photos=2))

    assert out.status_code == 201, out.content
    body = out.json()
    case = EnfCase.objects.get()
    assert case.fine_invoice is not None
    assert body["case_number"] == case.case_no
    assert body["total"] == f"{case.fine_invoice.total:.2f}"
    assert body["payer"]["name_bn"] == reg.owner_person.name_bn
    assert EnfEvidence.objects.filter(case=case).count() == 2

    for viewer in (inspector, person("dscc_admin")):
        profile = api(viewer).get(f"{M}profile/vehicle/{reg.vehicle_id}/").json()
        assert "Unpaid fines: 1" in [a["text_en"] for a in profile["alerts"]]
        assert case.case_no in str(profile["sections"])


def test_the_repeat_amount_is_applied(issued, inspector):
    reg = issued["reg"]
    send(inspector, form("vehicle", reg.vehicle_id))

    body = preview(inspector, "vehicle", reg.vehicle_id).json()

    assert body["lines"][0]["is_repeat"] is True


def test_the_same_key_files_once(issued, inspector):
    reg = issued["reg"]

    first = send(inspector, form("vehicle", reg.vehicle_id, photos=1))
    again = send(inspector, form("vehicle", reg.vehicle_id, photos=1))

    assert (first.status_code, again.status_code) == (201, 200)
    assert first.json()["case_id"] == again.json()["case_id"]
    assert EnfCase.objects.count() == 1


def test_the_same_key_with_another_form_is_refused(issued, inspector):
    reg = issued["reg"]
    send(inspector, form("vehicle", reg.vehicle_id))

    other = send(inspector, form("vehicle", reg.vehicle_id, place="অন্য স্থান"))

    assert other.status_code == 409
    assert EnfCase.objects.count() == 1


def test_without_the_right_to_file_everything_is_403(issued, person):
    reg, officer = issued["reg"], person("officer")

    assert api(officer).get(f"{M}offences/").status_code == 403
    assert preview(officer, "vehicle", reg.vehicle_id).status_code == 403
    assert send(officer, form("vehicle", reg.vehicle_id)).status_code == 403
    assert EnfCase.objects.count() == 0


def test_the_place_is_required_and_three_photos_are_the_most(issued, inspector):
    reg = issued["reg"]

    assert send(inspector, form("vehicle", reg.vehicle_id, place="")).status_code == 400
    assert send(inspector, form("vehicle", reg.vehicle_id, photos=4)).status_code == 400
    assert EnfCase.objects.count() == 0
