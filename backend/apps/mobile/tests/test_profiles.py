# ruff: noqa: F811
"""M1.3: the officer app's profiles: each type, the web's scope, the warnings and the photos."""

from datetime import timedelta

import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.db.backends.postgresql.psycopg_any import DateRange
from django.utils import timezone
from rest_framework.test import APIClient

from apps.compliance.models import FitnessCertificate
from apps.core.models import File
from apps.enforcement import services as enforcement
from apps.fleet.models import (
    ChassisMaster,
    DriverAssignment,
    Registration,
    VehicleGarage,
)
from apps.fleet.tests.factories import make_zone
from apps.geo.models import Garage
from apps.iam import access
from apps.iam.enums import ScopeType
from apps.iam.models import UserRole
from apps.licensing.models import Licence
from apps.police.models import PoliceDivision
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401
from apps.workflow.tests.test_registration_api import issued  # noqa: F401  (fixture)

pytestmark = pytest.mark.django_db
P = "/api/v1/mobile/profile/"
F = "/api/v1/mobile/files/"


def api(user=None) -> APIClient:
    c = APIClient()
    if user is not None:
        c.force_authenticate(user)
    return c


@pytest.fixture(autouse=True)
def _rules(db):
    call_command("seed_rules", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)


def get(user, kind, pk):
    return api(user).get(f"{P}{kind}/{pk}/")


def sections(body):
    return {s["key"]: {r["label_en"]: r for r in s["rows"]} for s in body["sections"]}


def alerts(body):
    return [a["text_en"] for a in body["alerts"]]


def test_a_vehicle_has_its_sections_with_the_nid_and_mobile_in_full(issued, person):
    reg, officer = issued["reg"], person("officer")

    out = get(officer, "vehicle", reg.vehicle_id)

    assert out.status_code == 200, out.content
    body = out.json()
    assert body["title_en"] == reg.plate_no_en
    assert body["status"]["code"] == "ACTIVE"
    found = sections(body)
    assert {"registration", "vehicle", "owner", "driver", "fitness", "cases"} <= set(found)
    owner = reg.owner_person
    assert found["owner"]["Name"]["value_bn"] == owner.name_bn
    assert found["owner"]["Name"]["link"] == {"type": "person", "id": str(owner.pk)}
    assert found["owner"]["Mobile"]["value_en"] == owner.mobile
    assert len(found["owner"]["NID"]["value_en"]) in (10, 13, 17)
    assert found["registration"]["Registration number"]["value_en"] == reg.registration_no


def test_a_vehicle_without_a_driver_says_so(issued, person):
    reg = issued["reg"]
    DriverAssignment.objects.filter(vehicle=reg.vehicle).delete()

    found = sections(get(person("officer"), "vehicle", reg.vehicle_id).json())

    assert found["driver"]["Driver"]["value_bn"] == "চালক নেই"


def test_the_warnings_name_what_is_wrong(issued, person):
    reg = issued["reg"]
    FitnessCertificate.objects.filter(vehicle=reg.vehicle).update(
        issued_on=timezone.localdate() - timedelta(days=400),
        valid_until=timezone.localdate() - timedelta(days=1),
    )
    Registration.objects.filter(pk=reg.pk).update(status="SUSPENDED")

    texts = alerts(get(person("officer"), "vehicle", reg.vehicle_id).json())

    assert "The registration is suspended" in texts
    assert "No valid fitness certificate" in texts


def test_another_zones_officer_does_not_open_the_vehicle(issued, person):
    elsewhere = person("officer", zone=make_zone("Z7", "ঘ", "GHA"))

    assert get(elsewhere, "vehicle", issued["reg"].vehicle_id).status_code == 404


def test_police_get_the_plate_and_the_case_button_only(issued, person):
    reg = issued["reg"]
    police = person("police_inspector", scope=ScopeType.ALL)
    division = PoliceDivision.objects.create(code="TEST", name_bn="পরীক্ষা", name_en="Test")
    UserRole.objects.filter(user=police).update(
        scope_type=ScopeType.POLICE_DIVISION, scope_ids=[division.pk]
    )
    access.bump_user_version(police.pk)

    body = get(police, "vehicle", reg.vehicle_id).json()

    assert body["title_en"] == reg.plate_no_en
    assert body["sections"] == [] and body["status"] is None
    assert body["actions"] == {"file_case": True, "check_tags": False}
    assert reg.owner_person.name_en not in str(body)


def test_the_case_button_needs_the_right_to_file(issued, person):
    reg = issued["reg"]

    assert get(person("officer"), "vehicle", reg.vehicle_id).json()["actions"] == {
        "file_case": False,
        "check_tags": False,
    }
    assert get(person("dscc_admin"), "vehicle", reg.vehicle_id).json()["actions"] == {
        "file_case": True,
        "check_tags": False,
    }


def test_a_person_shows_the_owner_part_and_the_vehicles(issued, person):
    reg, officer = issued["reg"], person("officer")

    body = get(officer, "person", reg.owner_person_id).json()

    assert body["title_bn"] == reg.owner_person.name_bn
    found = sections(body)
    assert found["owner"]["Vehicle"]["link"] == {"type": "vehicle", "id": str(reg.vehicle_id)}
    assert found["person"]["Mobile"]["value_en"] == reg.owner_person.mobile


def test_who_may_not_open_people_gets_nothing(issued, person):
    owner = issued["reg"].owner_person_id

    assert get(person("finance_officer"), "person", owner).status_code in (403, 404)


def test_only_signed_in_staff_and_known_types(issued, django_user_model, person):
    vehicle = issued["reg"].vehicle_id
    citizen = django_user_model.objects.create_user(
        "profile-citizen@example.com", "pw-12345-test", user_type="CITIZEN"
    )

    assert get(None, "vehicle", vehicle).status_code in (401, 403)
    assert get(citizen, "vehicle", vehicle).status_code == 403
    assert get(person("officer"), "garage", vehicle).status_code == 404


def test_an_unknown_licence_is_404(issued, person):
    assert get(person("dscc_admin"), "licence", issued["reg"].vehicle_id).status_code == 404


def test_photos_are_served_only_to_those_who_may_see_them(
    issued, person, django_user_model, object_store
):
    images = File.objects.filter(mime_type__startswith="image/")
    photo = images.filter(purpose="VEHICLE_PHOTO").first() or images.first()
    assert photo is not None, "the issued application uploads pictures"
    object_store[photo.object_key] = b"picture-bytes"
    officer = person("officer")

    ok = api(officer).get(f"{F}{photo.pk}/")
    citizen = django_user_model.objects.create_user(
        "photo-citizen@example.com", "pw-12345-test", user_type="CITIZEN"
    )

    assert ok.status_code == 200 and ok["Content-Type"].startswith("image/")
    assert ok["Cache-Control"] == "private, no-store" and ok.content == b"picture-bytes"
    assert api(citizen).get(f"{F}{photo.pk}/").status_code == 403
    assert api().get(f"{F}{photo.pk}/").status_code in (401, 403)


def test_a_document_that_is_not_a_picture_is_404(issued, person):
    other = File.objects.first()
    assert other is not None
    File.objects.filter(pk=other.pk).update(mime_type="application/pdf")

    assert api(person("officer")).get(f"{F}{other.pk}/").status_code == 404


def test_an_unpaid_fine_is_warned_and_listed(issued, person):
    for command in ("seed_fees", "seed_police", "seed_settings", "seed_offences"):
        call_command(command, verbosity=0)
    reg = issued["reg"]
    police = person("police_inspector", scope=ScopeType.ALL)
    case = enforcement.file_case(
        actor=police,
        offence_code="R19-OVERSPEED",
        subject_type="VEHICLE",
        subject_id=reg.vehicle_id,
        police_division_id=PoliceDivision.objects.get(code="WARI").pk,
        request=None,
    )

    body = get(person("dscc_admin"), "vehicle", reg.vehicle_id).json()

    assert "Unpaid fines: 1" in alerts(body)
    assert any(text.startswith("Fees due: Tk") for text in alerts(body))
    cases = sections(body)["cases"]
    assert cases["Cases"]["value_en"] == "1"
    assert cases[case.case_no]["value_en"] == "Filed"


def test_an_expired_garage_licence_and_a_frozen_chassis_are_warned(issued, person):
    reg = issued["reg"]
    link = VehicleGarage.objects.filter(vehicle=reg.vehicle).first()
    assert link is not None, "the issued registration has a garage"
    today = timezone.localdate()
    # the issued application's garage already holds a licence: let it lapse
    licences = Licence.objects.filter(kind="GARAGE", subject_id=link.garage_id)
    if not licences.exists():
        Licence.objects.create(
            kind="GARAGE",
            licence_no="GL-TEST-0001",
            holder_person=reg.owner_person,
            subject_type=ContentType.objects.get_for_model(Garage),
            subject_id=link.garage_id,
            valid_from=today,
        )
    licences.update(valid_from=today - timedelta(days=400), valid_until=today - timedelta(days=1))
    licence = licences.get()
    chassis = ChassisMaster.objects.get(chassis_no=reg.vehicle.chassis_no)
    ChassisMaster.objects.filter(pk=chassis.pk).update(frozen_at=timezone.now())
    reg.vehicle.chassis_master = chassis
    reg.vehicle.save(update_fields=["chassis_master", "updated_at"])

    body = get(person("dscc_admin"), "vehicle", reg.vehicle_id).json()

    assert "The garage licence is not valid" in alerts(body)
    assert "The chassis is frozen" in alerts(body)
    row = sections(body)["garage"]["Licence"]
    assert row["value_en"] == licence.licence_no
    assert row["link"] == {"type": "licence", "id": str(licence.pk)}


def test_a_driving_licence_profile(issued, person):
    owner = issued["reg"].owner_person
    today = timezone.localdate()
    licence = Licence.objects.create(
        kind="DRIVING",
        licence_no="DL-TEST-0001",
        holder_person=owner,
        valid_from=today - timedelta(days=400),
        valid_until=today - timedelta(days=1),
    )

    # a licence of no ward is outside a zone officer's view, as on the web
    assert get(person("dscc_admin"), "licence", licence.pk).status_code == 404
    out = get(person("dscc_admin", scope=ScopeType.ALL), "licence", licence.pk)
    assert out.status_code == 200, out.content
    body = out.json()

    assert body["title_en"] == "DL-TEST-0001"
    assert body["subtitle_en"] == "E-rickshaw Driving Licence"
    assert alerts(body) == ["Not valid: Expired"]
    assert body["actions"] == {"file_case": True, "check_tags": False}
    holder = sections(body)["licence"]["Holder"]
    assert holder["link"] == {"type": "person", "id": str(owner.pk)}


def test_the_vehicle_profile_names_the_drivers_licence(issued, person):
    reg = issued["reg"]
    driver = reg.owner_person
    today = timezone.localdate()
    licence = Licence.objects.create(
        kind="DRIVING",
        licence_no="DL-TEST-0003",
        holder_person=driver,
        valid_from=today,
        valid_until=today + timedelta(days=365),
    )
    DriverAssignment.objects.filter(vehicle=reg.vehicle).delete()
    DriverAssignment.objects.create(
        vehicle=reg.vehicle, driver_person=driver, shift="DAY", period=DateRange(today, None)
    )

    body = get(person("dscc_admin", scope=ScopeType.ALL), "vehicle", reg.vehicle_id).json()

    row = sections(body)["driver"]["Driving licence"]
    assert row["value_en"] == licence.licence_no
    assert row["link"] == {"type": "licence", "id": str(licence.pk)}
