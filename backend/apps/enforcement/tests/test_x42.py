# ruff: noqa: F811
"""X4.2: accidents with vehicles, people and statuses; cases, fines and accidents on the profiles,
the inspector's panel, the police dashboard, the Blue Book and the datasets."""

import itertools
from datetime import timedelta

import pytest
from django.core.management import call_command
from django.db import connection
from django.utils import timezone
from psycopg.types.range import DateRange
from rest_framework.test import APIClient

from apps.core.exceptions import BusinessRuleError
from apps.core.models import EventLog
from apps.enforcement import history, selectors, services
from apps.enforcement.enums import AccidentStatus, Injury, PersonRole, SubjectType
from apps.enforcement.models import EnfAccident
from apps.enforcement.tests.test_enforcement import officer
from apps.fleet.bluebook_records import build_records
from apps.fleet.models import VehicleOwnership
from apps.fleet.tests.factories import make_driver, make_person, make_row_vehicle
from apps.licensing import services as licensing
from apps.licensing.enums import LicenceKind
from apps.notify import audiences, catalogue
from apps.notify.models import EventRule
from apps.police.dashboard import dashboard
from apps.police.models import PoliceDivision
from apps.reports import datasets
from apps.workflow import inspection_context
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401  (fixtures)
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_w81 import fees, issued  # noqa: F401

pytestmark = pytest.mark.django_db

URL = "/api/v1/enforcement/accidents/"
HISTORY = "/api/v1/enforcement/history/"
SPEED = "R19-OVERSPEED"  # 1000
_n = itertools.count(1)


@pytest.fixture(autouse=True)
def seeds(db, masters):
    for command in ("seed_rules", "seed_fees", "seed_police", "seed_settings", "seed_offences"):
        call_command(command, verbosity=0)
    call_command("seed_templates", verbosity=0)


@pytest.fixture
def division(db):
    return PoliceDivision.objects.get(code="WARI")


@pytest.fixture
def other_division(db):
    return PoliceDivision.objects.get(code="LALBAGH")


@pytest.fixture
def case_officer(django_user_model, division):
    return officer(django_user_model, "case_officer", division)


@pytest.fixture
def clerk(django_user_model):
    return django_user_model.objects.create_user(
        "x42-clerk@dscc.local", "pw-12345-test", user_type="STAFF"
    )


def api(user) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


def owned_vehicle(clerk, name="OTHER OWNER"):
    vehicle = make_row_vehicle()
    owner = make_person(clerk, name_bn="অন্য মালিক", name_en=name)
    VehicleOwnership.objects.create(
        vehicle=vehicle,
        person=owner,
        period=DateRange(timezone.localdate() - timedelta(days=30), None),
        acquired_by="PURCHASE",
    )
    return vehicle, owner


def record(actor, division, **over):
    body = {
        "police_division_id": division.pk,
        "accident_date": timezone.localdate(),
        "location_bn": "গুলিস্তান",
        "location_en": "Gulistan",
        **over,
    }
    return services.record_accident(actor=actor, **body)


@pytest.fixture
def crash(issued, case_officer, division, clerk):
    """Two vehicles (the first with its driver identified) and two people."""
    second, second_owner = owned_vehicle(clerk)
    driver = make_driver(clerk, name_bn="চালক সেলিম", name_en="SELIM")
    accident = record(
        case_officer,
        division,
        vehicles=[
            {
                "vehicle_id": issued["reg"].vehicle_id,
                "driver_profile_id": driver.driver_profile.pk,
            },
            {"vehicle_id": second.pk},
        ],
        people=[
            {"name": "পথচারী রিনা", "role": PersonRole.PEDESTRIAN, "injury": Injury.SERIOUS},
            {"driver_profile_id": driver.driver_profile.pk, "role": PersonRole.DRIVER},
        ],
        police_station="ওয়ারী থানা",
    )
    return {
        "accident": accident,
        "first": issued["reg"].vehicle,
        "first_owner": issued["owner"],
        "second": second,
        "second_owner": second_owner,
        "driver": driver,
        "reg": issued["reg"],
    }


# ---------------------------------------------------------------------------- recording


def test_the_vehicles_keep_that_days_owner_and_the_people_their_injuries(crash):
    accident = crash["accident"]
    first, second = accident.vehicles.order_by("created_at")
    assert (first.owner_person, second.owner_person) == (
        crash["first_owner"],
        crash["second_owner"],
    )
    assert first.driver_profile == crash["driver"].driver_profile and second.driver_profile is None
    people = {p.role: p for p in accident.people.all()}
    assert people["PEDESTRIAN"].name == "পথচারী রিনা" and people["PEDESTRIAN"].person is None
    assert people["DRIVER"].person == crash["driver"] and people["DRIVER"].name == ""
    assert accident.status == AccidentStatus.REPORTED
    assert accident.police_station == "ওয়ারী থানা"
    events = EventLog.objects.filter(code="accident.recorded")
    assert sorted(e.payload["vehicle_id"] for e in events) == sorted(
        [str(crash["first"].pk), str(crash["second"].pk)]
    )


def test_what_cannot_be_recorded(case_officer, division, clerk):
    vehicle, _ = owned_vehicle(clerk)
    for over, code in (
        ({}, "ACCIDENT_SUBJECT_REQUIRED"),
        ({"vehicles": [{"vehicle_id": vehicle.pk}] * 2}, "ACCIDENT_VEHICLE_TWICE"),
        ({"people": [{"role": "PASSENGER"}]}, "ACCIDENT_PERSON_NAME_REQUIRED"),
        ({"people": [{"name": "ক", "role": "PILOT"}]}, "ACCIDENT_PERSON_INVALID"),
        (
            {
                "vehicles": [{"vehicle_id": vehicle.pk}],
                "accident_date": timezone.localdate() + timedelta(days=1),
            },
            "ACCIDENT_DATE_IN_FUTURE",
        ),
    ):
        with pytest.raises(BusinessRuleError) as exc:
            record(case_officer, division, **over)
        assert exc.value.code == code, over
    assert not EnfAccident.objects.exists()
    # a person alone, or a vehicle that is not in the register, is enough
    assert record(case_officer, division, people=[{"name": "ক", "role": "OTHER"}]).pk
    assert record(case_officer, division, vehicles=[{"description": "একটি বাস"}]).pk


def test_each_owner_the_identified_driver_and_the_zone_are_told(crash):
    told = []
    for event in EventLog.objects.filter(code="accident.recorded"):
        ctx = catalogue.build("accident.recorded", event.payload)
        assert ctx is not None
        got = {
            rule.audience: [r.person for r in audiences.resolve(rule.audience, ctx)]
            for rule in EventRule.objects.filter(event_code="accident.recorded", is_active=True)
        }
        assert "ZONE_ROLE:officer" in got
        assert ctx.vehicle is not None
        told.append((ctx.vehicle, got["OWNER"], got["INVOLVED_DRIVER"]))
    by_vehicle = {vehicle.pk: (owner, driver) for vehicle, owner, driver in told}
    assert by_vehicle[crash["first"].pk] == ([crash["first_owner"]], [crash["driver"]])
    assert by_vehicle[crash["second"].pk] == ([crash["second_owner"]], [])


# ---------------------------------------------------------------------------- statuses


def test_an_accident_moves_only_along_its_chain(case_officer, division, clerk, django_user_model):
    vehicle, _ = owned_vehicle(clerk)
    accident = record(case_officer, division, vehicle_id=vehicle.pk)

    def move(to, actor=case_officer):
        return services.move_accident(actor=actor, accident=accident, to=to, note="কারণ")

    for to in (AccidentStatus.CLOSED, AccidentStatus.FORWARDED, AccidentStatus.REPORTED):
        with pytest.raises(BusinessRuleError) as exc:
            move(to)
        assert exc.value.code == "ACCIDENT_MOVE_NOT_ALLOWED"
    # recording an accident is not the right to investigate it
    recorder = officer(django_user_model, "officer")
    with pytest.raises(BusinessRuleError) as exc:
        move(AccidentStatus.UNDER_INVESTIGATION, recorder)
    assert exc.value.code == "PERMISSION_REQUIRED"

    assert move(AccidentStatus.UNDER_INVESTIGATION).resolved_at is None
    closed = move(AccidentStatus.FORWARDED)
    assert closed.resolved_by == case_officer and closed.resolved_at and closed.is_closed
    for status in AccidentStatus:
        with pytest.raises(BusinessRuleError):
            move(status)
    with pytest.raises(BusinessRuleError) as exc:
        services.attach_accident_files(actor=case_officer, accident=closed, file_ids=[])
    assert exc.value.code == "ACCIDENT_CLOSED"
    assert EventLog.objects.filter(code="accident.status_changed").count() == 2


def test_another_divisions_officer_cannot_move_it(
    case_officer, division, other_division, clerk, django_user_model
):
    vehicle, _ = owned_vehicle(clerk)
    accident = record(case_officer, division, vehicle_id=vehicle.pk)
    away = officer(django_user_model, "case_officer", other_division)
    assert api(away).get(f"{URL}{accident.pk}/").status_code == 404
    out = api(away).post(
        f"{URL}{accident.pk}/status/", {"status": "UNDER_INVESTIGATION"}, format="json"
    )
    assert out.status_code == 404
    with pytest.raises(BusinessRuleError) as exc:
        services.move_accident(actor=away, accident=accident, to="UNDER_INVESTIGATION")
    assert exc.value.code == "OUTSIDE_YOUR_AREA"


# ---------------------------------------------------------------------------- API


def test_the_api_records_two_vehicles_and_shows_staff_the_people_in_full(
    issued, case_officer, division, clerk
):
    second, second_owner = owned_vehicle(clerk)
    c = api(case_officer)
    options = c.get(f"{URL}options/").json()
    assert options["divisions"] == [
        {"id": str(division.pk), "name_bn": division.name_bn, "name_en": division.name_en}
    ]
    found = c.post(f"{URL}search/", {"q": second.chassis_no}, format="json").json()["results"]
    assert [r["subject_id"] for r in found] == [str(second.pk)]
    info = c.post(f"{URL}vehicle-info/", {"vehicle_id": str(second.pk)}, format="json").json()
    assert info["owner"]["name_en"] == second_owner.name_en
    body = {
        "police_division_id": str(division.pk),
        "accident_date": str(timezone.localdate()),
        "accident_time": "00:00",
        "location_bn": "মতিঝিল",
        "location_en": "Motijheel",
        "vehicles": [
            {"vehicle_id": str(issued["reg"].vehicle_id)},
            {"vehicle_id": str(second.pk)},
        ],
        "people": [{"name": "রিনা", "mobile": "01711000000", "role": "PASSENGER",
                    "injury": "MINOR"}],
    }  # fmt: skip
    first = c.post(URL, body, format="json", HTTP_IDEMPOTENCY_KEY="x42-1")
    again = c.post(URL, body, format="json", HTTP_IDEMPOTENCY_KEY="x42-1")
    assert (first.status_code, again.status_code) == (201, 200), first.content
    assert EnfAccident.objects.count() == 1
    shown = first.json()
    assert [v["label"]["en"] for v in shown["vehicles"]] == [
        issued["reg"].plate_no_en,
        second.chassis_no,
    ]
    assert shown["people"][0]["mobile"] == "01711000000" and shown["injured_count"] == 1
    assert shown["moves"] == ["UNDER_INVESTIGATION"]


# ---------------------------------------------------------------------------- history


def file_speed(case_officer, division, vehicle_id, **over):
    return services.file_case(
        actor=case_officer,
        offence_code=SPEED,
        subject_type=SubjectType.VEHICLE,
        subject_id=vehicle_id,
        police_division_id=division.pk,
        **over,
    )


def test_a_case_and_an_accident_appear_on_every_related_profile_and_in_the_blue_book(
    crash, case_officer, division
):
    case = file_speed(case_officer, division, crash["first"].pk)
    accident = crash["accident"]
    boss = case_officer

    for result in (
        history.of_vehicle(boss, crash["first"].pk),
        history.of_person(boss, crash["first_owner"]),
    ):
        assert [c["case_no"] for c in result["cases"]] == [case.case_no]
        assert [a["accident_no"] for a in result["accidents"]] == [accident.accident_no]
        assert result["unpaid_total"] == "1000.00"
    # the driver of the accident, and the other vehicle and its owner, see the accident only
    for result in (
        history.of_person(boss, crash["driver"]),
        history.of_vehicle(boss, crash["second"].pk),
        history.of_person(boss, crash["second_owner"]),
    ):
        assert [a["accident_no"] for a in result["accidents"]] == [accident.accident_no]
        assert result["cases"] == [] and result["unpaid_total"] == "0.00"

    records = build_records(crash["reg"], timezone.localdate())
    assert [c["case_no"] for c in records["cases"]] == [case.case_no]
    assert [a["accident_no"] for a in records["accidents"]] == [accident.accident_no]
    assert records["accidents"][0]["status"] == "REPORTED"


def test_one_driver_across_their_licence_and_the_vehicle_they_drove(
    issued, case_officer, division, clerk
):
    driver = make_driver(clerk, name_bn="চালক", name_en="DRIVER")
    licence = licensing.issue(actor=clerk, kind=LicenceKind.DRIVING, holder_person=driver)
    named = file_speed(
        case_officer,
        division,
        issued["reg"].vehicle_id,
        driver_profile_id=driver.driver_profile.pk,
    )
    own = services.file_case(
        actor=case_officer,
        offence_code="R19-SIGNAL",
        subject_type=SubjectType.DRIVING_LICENCE,
        subject_id=licence.pk,
        police_division_id=division.pk,
    )
    out = api(case_officer).get(HISTORY, {"licence": str(licence.pk)})
    assert out.status_code == 200, out.content
    assert {c["case_no"] for c in out.json()["cases"]} == {named.case_no, own.case_no}


def test_history_follows_what_the_reader_may_read(
    crash, case_officer, division, other_division, django_user_model
):
    file_speed(case_officer, division, crash["first"].pk)
    vehicle = {"vehicle": str(crash["first"].pk)}
    away = officer(django_user_model, "case_officer", other_division)
    seen = api(away).get(HISTORY, vehicle).json()
    assert (seen["case_count"], seen["accident_count"]) == (0, 0)
    inspector = officer(django_user_model, "police_inspector", division)
    # ADR-X88: the inspector reads the cases of their division
    assert api(inspector).get(HISTORY, vehicle).json()["case_count"] == 1
    reader = officer(django_user_model, "police_countersigner", division)
    assert api(reader).get(HISTORY, vehicle).status_code == 403
    assert api(case_officer).get(HISTORY, vehicle).json()["case_count"] == 1
    assert api(case_officer).get(HISTORY, {}).status_code == 400
    both = {**vehicle, "person": str(crash["first_owner"].pk)}
    assert api(case_officer).get(HISTORY, both).status_code == 400


def test_the_inspector_sees_the_vehicles_records_without_names(crash, case_officer, division):
    case = file_speed(case_officer, division, crash["first"].pk)
    panel = inspection_context.violation_history(crash["first"])
    assert panel["available"]
    numbers = {(i["kind"], i["number"]) for i in panel["items"]}
    assert numbers == {("CASE", case.case_no), ("ACCIDENT", crash["accident"].accident_no)}
    assert next(i for i in panel["items"] if i["kind"] == "CASE")["unpaid"]
    text = str(panel)
    for someone in (crash["first_owner"], crash["driver"], crash["second_owner"]):
        assert someone.name_en not in text and someone.name_bn not in text


# ---------------------------------------------------------------------------- dashboard, datasets


def test_the_dashboard_counts_the_divisions_cases_fines_and_accidents(
    crash, case_officer, division, other_division, django_user_model
):
    file_speed(case_officer, division, crash["first"].pk)
    mine = dashboard(officer(django_user_model, "police_inspector", division))
    assert mine["cases"]["today"] == 1 and mine["cases"]["this_month"] == 1
    assert mine["cases"]["unpaid_fines"] == "1000.00"
    assert [(o["offence_code"], o["count"]) for o in mine["cases"]["top_offences"]] == [(SPEED, 1)]
    assert mine["accidents"]["REPORTED"] == 1 and mine["accidents_this_month"] == 1
    away = dashboard(officer(django_user_model, "police_inspector", other_division))
    assert away["cases"]["this_month"] == 0 and away["cases"]["unpaid_fines"] == "0.00"
    assert away["accidents_this_month"] == 0


def run(user, dataset, columns, **kwargs):
    return datasets.run_definition({"dataset": dataset, "columns": columns, **kwargs}, user)


def test_the_cases_dataset_says_who_pays_and_where(
    crash, case_officer, division, other_division, django_user_model
):
    from apps.fleet.tests.factories import make_ward, make_zone

    ward = make_ward(71, make_zone("Z8", "জ", "JA"))
    case = file_speed(case_officer, division, crash["first"].pk, ward_id=ward.pk)
    columns = [
        "case_no", "offence", "payer_name", "payer_type", "payment_status", "fine_amount",
        "ward", "zone",
    ]  # fmt: skip
    [row] = run(case_officer, "CASES", columns)
    assert row == {
        "case_no": case.case_no,
        "offence": case.offence_type.title_en,
        "payer_name": crash["first_owner"].name_en,
        "payer_type": "OWNER",
        "payment_status": "UNPAID",
        "fine_amount": "1000.00",
        "ward": 71,
        "zone": crash["reg"].op_zone.code,
    }
    assert run(case_officer, "CASES", ["case_no"], filters={"ward": str(ward.pk)})
    away = officer(django_user_model, "case_officer", other_division)
    assert run(away, "CASES", ["case_no"]) == []
    assert run(away, "ACCIDENTS", ["accident_no"]) == []
    [accident] = run(case_officer, "ACCIDENTS", ["accident_no", "vehicle_plate", "status"])
    assert crash["reg"].plate_no_en in accident["vehicle_plate"]


def test_case_readers_read_accidents_in_their_scope_only(
    crash, django_user_model, division, other_division
):
    cro = officer(django_user_model, "cro")
    assert selectors.readable_accidents(cro).count() == 1
    nobody = django_user_model.objects.create_user(
        "x42-none@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    assert selectors.readable_accidents(nobody).count() == 0


# ---------------------------------------------------------------------------- the data migration


def test_old_accidents_keep_their_vehicle_and_get_the_new_statuses(case_officer, division, clerk):
    from django.db.migrations.executor import MigrationExecutor

    vehicle, owner = owned_vehicle(clerk)

    def migrate(name):
        # inside the test's transaction: let deferred checks run between the steps
        with connection.cursor() as cur:
            cur.execute("SET CONSTRAINTS ALL IMMEDIATE")
        call_command("migrate", "enforcement", name, verbosity=0)

    def historical(name):
        state = MigrationExecutor(connection).loader.project_state(("enforcement", name))
        return state.apps.get_model("enforcement", "EnfAccident")

    try:
        migrate("0007")
        old = historical("0007_x41_case_payer_place").objects.create(
            accident_no="ACC-OLD-1",
            vehicle_id=vehicle.pk,
            owner_person_id=owner.pk,
            police_division_id=division.pk,
            accident_date=timezone.localdate(),
            location_bn="ক",
            location_en="a",
            status="FORWARDED_TO_COURT",
            reported_by_id=case_officer.pk,
        )
        migrate("0010")
        accident = EnfAccident.objects.get(pk=old.pk)
        assert accident.status == AccidentStatus.FORWARDED
        row = accident.vehicles.get()
        assert (row.vehicle_id, row.owner_person_id) == (vehicle.pk, owner.pk)
        migrate("0007")
        back = historical("0007_x41_case_payer_place").objects.get(pk=old.pk)
        assert (back.vehicle_id, back.status) == (vehicle.pk, "FORWARDED_TO_COURT")
    finally:
        migrate("0010")
