# ruff: noqa: F811
"""W8.1 against its prompt: what the officer reviews, the new documents and whether their reprint
is free, a ward change re-formatting the number, the owner asking in the portal, and the driver's
profile."""

from decimal import Decimal
from types import SimpleNamespace

import pytest
from django.utils import timezone

from apps.core import settings_store
from apps.core.models import AuditLog, EventLog, File
from apps.fleet import services as fleet_services
from apps.fleet.models import DocumentPrint, RegistrationNumberHistory
from apps.geo.models import Area, Ward
from apps.workflow import approvals, plate_print, selectors
from apps.workflow.enums import ApplicationState, ApplicationType
from apps.workflow.models import Application
from apps.workflow.serializers import ApplicationDetailSerializer
from apps.workflow.tests.test_engine import (  # noqa: F401
    masters,
    open_task,
    person,
    verify_docs,
    world,
)
from apps.workflow.tests.test_issuance import object_store  # noqa: F401
from apps.workflow.tests.test_w81 import (  # noqa: F401  (fixtures and helpers)
    R_URL,
    a_driver,
    api,
    fees,
    finish,
    free_the_vehicle,
    issued,
    pay_invoice,
    request_for,
    upload_for,
)

pytestmark = pytest.mark.django_db


def book(reg):
    return reg.blue_books.get(superseded_by__isnull=True)


def an_area(number: int, zone) -> Area:
    ward, _ = Ward.objects.get_or_create(
        number=number,
        defaults={"name_bn": f"ওয়ার্ড {number}", "name_en": f"Ward {number}", "op_zone": zone},
    )
    return Area.objects.create(ward=ward, name_bn="নতুন পাড়া", name_en=f"New Para {number}")


def rows_of(app, viewer=None):
    """The requested change as ``viewer`` sees it (a staff member unless said otherwise)."""
    viewer = viewer or SimpleNamespace(user_type="STAFF", is_authenticated=False, pk=None)
    context = {"request": SimpleNamespace(user=viewer)}
    data = ApplicationDetailSerializer(app, context=context).data["service_request"]
    return {r["key"]: (r["before"], r["after"]) for r in data["rows"]}


# ------------------------------------------------------------------ what the officer reviews


def test_the_reviewer_sees_old_and_new_values_also_after_they_are_applied(issued, person):
    owner = issued["owner"]
    old_name = owner.name_en
    app = request_for(issued, ApplicationType.OWNER_CHANGE, {"name_en": "Changed Name"})
    assert rows_of(app)["name_en"] == (old_name, "Changed Name")
    finish(issued, person, app, "OWNER_CHANGE")
    assert rows_of(app)["name_en"] == (old_name, "Changed Name")


def test_a_battery_request_shows_the_battery_it_replaces(issued):
    app = request_for(issued, ApplicationType.VEHICLE_CHANGE, {"battery_type": "LIFEPO4"})
    before, after = rows_of(app)["battery_type"]
    assert after == "LIFEPO4" and before == issued["reg"].vehicle.battery_type


def test_a_driver_request_names_the_driver_and_a_new_registration_has_no_such_block(issued):
    free_the_vehicle(issued)
    driver = a_driver(issued)
    app = request_for(
        issued,
        ApplicationType.DRIVER_CHANGE,
        {"action": "ADD", "driver_person_id": str(driver.pk), "shift": "DAY"},
    )
    assert "New Driver" in rows_of(app)["driver"][1]
    original = Application.objects.get(pk=issued["original"].pk)
    assert ApplicationDetailSerializer(original, context={}).data["service_request"] is None
    # the driver's profile lists the request about them, though the owner applied
    listed = selectors.applications_for_profile(issued["world"].actor, person=driver)
    assert app.application_no in [row["application_no"] for row in listed]


def test_a_profile_lists_every_application_and_not_only_the_first_twenty(issued):
    """REVISION_W §"Request numbers": the vehicle, owner and driver profiles list **all**
    application numbers. The selector used to cut the list at twenty (W11.1 follow-up), so a
    vehicle with a long history silently hid its older applications — and the officer could not
    answer "what else did this owner apply for".

    The applications are written straight to the table: the selector's promise is about what it
    **lists**, and the service-request path only allows one open request of a kind at a time, so
    twenty-one of them cannot be made through it.

    They are filed by the counter (``created_by``), because that is who sees them: the counter's
    own applications are visible to it whatever its scope (``scope_applications`` falls back to
    ``created_by`` when the user holds no ``page.applications`` permission).
    """
    vehicle = issued["reg"].vehicle
    person_row = issued["original"].applicant_person
    actor = issued["world"].actor
    for n in range(21):
        Application.objects.create(
            application_no=f"DSCC-ER-2026-{n:06d}",
            type=ApplicationType.FITNESS_RENEWAL,
            channel="COUNTER",
            vehicle=vehicle,
            applicant_person=person_row,
            state=ApplicationState.UNDER_DSCC_VERIFICATION,
            submitted_at=timezone.now(),
            created_by=actor,
            op_zone=issued["world"].zone,
        )
    listed = selectors.applications_for_profile(issued["world"].actor, vehicle=vehicle)
    numbers = [row["application_no"] for row in listed]
    assert len(numbers) == 22, "the profile must list every application, not the first twenty"
    assert len(set(numbers)) == len(numbers)


# ------------------------------------------------------------------ new documents


def test_an_owner_change_issues_a_new_blue_book_with_the_new_name(issued, person):
    before = book(issued["reg"])
    app = request_for(issued, ApplicationType.OWNER_CHANGE, {"name_en": "Changed Name"})
    finish(issued, person, app, "OWNER_CHANGE")
    after = book(issued["reg"])
    assert after.pk != before.pk and after.snapshot["owner"]["name_en"] == "Changed Name"
    assert EventLog.objects.filter(code="registration.documents_needed").exists()


def test_a_battery_change_keeps_the_blue_book(issued, person):
    before = book(issued["reg"])
    app = request_for(issued, ApplicationType.VEHICLE_CHANGE, {"battery_type": "LIFEPO4"})
    finish(issued, person, app, "VEHICLE_CHANGE")
    assert book(issued["reg"]).pk == before.pk


def printed(reg, kind) -> DocumentPrint:
    f = File.objects.create(
        bucket="b",
        object_key=f"p/{kind.doc_type}/{DocumentPrint.objects.count()}",
        original_name="p.pdf",
        mime_type="application/pdf",
        size_bytes=1,
        sha256="0" * 64,
        purpose="GENERATED_PDF",
    )
    return DocumentPrint.objects.create(
        registration=reg, doc_type=kind.doc_type, cycle_no=1, file=f, printed_at=timezone.now()
    )


def set_docs_free(actor, value: bool) -> None:
    settings_store.save_current(
        "SERVICE_DOCS_FREE", value, group="DSCC", actor=actor, reason="test"
    )


@pytest.mark.parametrize("free", [True, False])
def test_the_card_after_an_owner_change_is_free_or_charged_by_the_setting(issued, person, free):
    reg = issued["reg"]
    set_docs_free(issued["world"].actor, free)
    printed(reg, plate_print.CARD)

    def charged() -> bool:
        return plate_print.status(reg, kind=plate_print.CARD)["fee_required"]

    assert charged() is True  # an ordinary reprint
    app = request_for(issued, ApplicationType.OWNER_CHANGE, {"name_en": "Changed Name"})
    finish(issued, person, app, "OWNER_CHANGE")
    assert charged() is (not free)
    # the plate shows nothing of the owner: its reprint is charged either way
    printed(reg, plate_print.PLATE)
    assert plate_print.status(reg, kind=plate_print.PLATE)["fee_required"] is True
    printed(reg, plate_print.CARD)  # one free reprint per change
    assert charged() is True


# ------------------------------------------------------------------ ward change


def move_to(issued, person, area):
    app = request_for(
        issued,
        ApplicationType.OWNER_CHANGE,
        {"present_area": str(area.pk), "present_address_line": "বাড়ি ৫"},
    )
    finish(issued, person, app, "OWNER_CHANGE")
    issued["reg"].refresh_from_db()
    return app


def test_moving_to_another_ward_reformats_the_number_with_the_same_serial(issued, person):
    reg = issued["reg"]
    old_en, serial = reg.plate_no_en, reg.plate_serial
    printed(reg, plate_print.PLATE)
    area = an_area(61, reg.op_zone)
    app = move_to(issued, person, area)
    owner = issued["owner"]
    owner.refresh_from_db()
    assert owner.present_ward == area.ward and not owner.present_ward_overridden
    assert reg.plate_no_en != old_en and "-61-" in reg.plate_no_en
    assert reg.plate_serial == serial and reg.plate_no_en.endswith(f"{serial:05d}")
    row = RegistrationNumberHistory.objects.get(registration=reg)
    assert (row.old_plate_no_en, row.new_plate_no_en) == (old_en, reg.plate_no_en)
    assert row.application_id == app.pk
    assert AuditLog.objects.filter(
        entity="fleet.registration", entity_id=str(reg.pk), after__plate_no_en=reg.plate_no_en
    ).exists()
    assert book(reg).snapshot["registration"]["plate_no_en"] == reg.plate_no_en
    # the new number needs a new plate, free by default
    assert plate_print.status(reg)["fee_required"] is False
    shown = api(person("cro")).get(f"{R_URL}{reg.pk}/").json()["previous_numbers"]
    assert [n["plate_no_en"] for n in shown] == [old_en]


def test_a_new_address_in_the_same_ward_keeps_the_number(issued, person):
    reg = issued["reg"]
    first = an_area(62, reg.op_zone)
    move_to(issued, person, first)
    number = reg.plate_no_en
    second = Area.objects.create(ward=first.ward, name_bn="আরেক পাড়া", name_en="Another Para")
    move_to(issued, person, second)
    assert reg.plate_no_en == number
    assert RegistrationNumberHistory.objects.filter(registration=reg).count() == 1


def test_an_unknown_area_is_refused_before_the_fee(issued):
    from apps.core.exceptions import BusinessRuleError

    for value in ("not-an-id", "00000000-0000-0000-0000-000000000000"):
        with pytest.raises(BusinessRuleError) as err:
            request_for(issued, ApplicationType.OWNER_CHANGE, {"present_area": value})
        assert err.value.code == "ADDRESS_AREA_UNKNOWN"


def test_an_area_typed_under_other_moves_the_ward_chosen_by_hand(issued, person):
    reg = issued["reg"]
    ward = an_area(63, reg.op_zone).ward
    app = request_for(
        issued,
        ApplicationType.OWNER_CHANGE,
        {"present_area_other_text": "অচেনা পাড়া", "present_ward": str(ward.pk)},
    )
    assert rows_of(app)["present_ward"][1] == "63"
    finish(issued, person, app, "OWNER_CHANGE")
    reg.refresh_from_db()
    owner = issued["owner"]
    owner.refresh_from_db()
    assert (owner.present_area, owner.present_ward, owner.present_area_other_text) == (
        None,
        ward,
        "অচেনা পাড়া",
    )
    assert "-63-" in reg.plate_no_en


# ------------------------------------------------------------------ the citizen portal


@pytest.fixture
def owner_login(issued, django_user_model):
    return django_user_model.objects.create_user(
        "owner@example.com",
        None,
        user_type="CITIZEN",
        full_name_en="Owner",
        person=issued["owner"],
    )


def mine(issued, tail: str) -> str:
    return f"/api/v1/citizen/vehicles/{issued['reg'].vehicle_id}/{tail}/"


def test_an_owner_asks_for_a_battery_change_online(issued, owner_login):
    out = api(owner_login).post(
        mine(issued, "service-requests"),
        {"type": "VEHICLE_CHANGE", "payload": {"battery_type": "LIFEPO4"}},
        format="json",
    )
    assert out.status_code == 201, out.content
    app = Application.objects.get(pk=out.json()["id"])
    assert (app.channel, app.assisted_by) == ("ONLINE", None)
    invoice = app.invoices.get()
    assert invoice.payer_person_id == issued["owner"].pk and invoice.total == Decimal("575.00")
    seen = api(owner_login).get("/api/v1/citizen/applications/").json()
    assert str(app.pk) in str(seen)


@pytest.mark.parametrize("linked", [False, True])
def test_another_citizen_cannot_touch_the_vehicle(issued, django_user_model, linked):
    # also a citizen with a person record of their own: only the owner reaches the vehicle
    stranger = django_user_model.objects.create_user(
        "s@example.com",
        None,
        user_type="CITIZEN",
        person=a_driver(issued, nid="9990000999") if linked else None,
    )
    client = api(stranger)
    body = {"type": "VEHICLE_CHANGE", "payload": {"battery_type": "LIFEPO4"}}
    assert client.post(mine(issued, "service-requests"), body, format="json").status_code == 404
    assert client.get(mine(issued, "drivers")).status_code == 404


def test_an_owner_adds_a_driver_by_nid_which_is_not_stored(issued, owner_login):
    free_the_vehicle(issued)
    nid = "9990000777"
    driver = a_driver(issued, nid=nid)
    out = api(owner_login).post(
        mine(issued, "service-requests"),
        {"type": "DRIVER_CHANGE", "payload": {"action": "ADD", "driver_nid": nid, "shift": "DAY"}},
        format="json",
    )
    assert out.status_code == 201, out.content
    app = Application.objects.get(pk=out.json()["id"])
    assert app.form_data["request"]["driver_person_id"] == str(driver.pk)
    logged = [str(a.after) for a in AuditLog.objects.filter(entity_id=str(app.pk))]
    assert nid not in str(app.form_data) and nid not in "".join(logged)
    assert nid not in "".join(str(e.payload) for e in EventLog.objects.all())


def test_the_owner_does_not_learn_a_name_from_an_nid_until_dscc_approves(
    issued, owner_login, person
):
    free_the_vehicle(issued)
    nid = "9990000888"
    a_driver(issued, nid=nid)
    client = api(owner_login)
    made = client.post(
        mine(issued, "service-requests"),
        {"type": "DRIVER_CHANGE", "payload": {"action": "ADD", "driver_nid": nid, "shift": "DAY"}},
        format="json",
    ).json()
    seen = client.get(f"/api/v1/citizen/applications/{made['id']}/").json()
    shown = {r["key"]: r["after"] for r in seen["service_request"]["rows"]}
    assert shown["driver"].endswith("0888") and "New Driver" not in str(seen)
    app = Application.objects.get(pk=made["id"])
    assert "New Driver" in rows_of(app)["driver"][1]  # the officer sees who it is
    finish(issued, person, app, "DRIVER_CHANGE")
    after = client.get(f"/api/v1/citizen/applications/{made['id']}/").json()
    assert "New Driver" in str(after["service_request"])


def test_the_portal_never_takes_a_person_id_for_a_new_driver(issued, owner_login):
    free_the_vehicle(issued)
    driver = a_driver(issued)
    out = api(owner_login).post(
        mine(issued, "service-requests"),
        {
            "type": "DRIVER_CHANGE",
            "payload": {"action": "ADD", "driver_person_id": str(driver.pk), "shift": "DAY"},
        },
        format="json",
    )
    # X1.1 review M4: a portal refusal about a person is neutral; no person id is accepted
    assert out.status_code == 422 and out.json()["code"] == "CITIZEN_NEUTRAL_REFUSAL"


def test_an_owner_sees_who_drives_and_asks_to_remove_one(issued, owner_login):
    client = api(owner_login)
    drivers = client.get(mine(issued, "drivers")).json()
    current = fleet_services.selectors.current_drivers(issued["reg"].vehicle, timezone.localdate())
    assert {d["person_id"] for d in drivers} == {str(a.driver_person_id) for a in current}
    assert set(drivers[0]) == {"person_id", "name_bn", "name_en", "shift"}
    out = client.post(
        mine(issued, "service-requests"),
        {
            "type": "DRIVER_CHANGE",
            "payload": {"action": "REMOVE", "driver_person_id": drivers[0]["person_id"]},
        },
        format="json",
    )
    assert out.status_code == 201, out.content


# ------------------------------------------------------------------ correcting the area (FX2-6)


def test_the_screen_is_told_when_an_officer_may_correct_the_area(issued, person):
    app = request_for(issued, ApplicationType.OWNER_CHANGE, {"name_en": "Changed Name"})
    officer, other = person("verification_officer"), person("cro")

    def may(user) -> bool:
        app.refresh_from_db()
        context = {"request": SimpleNamespace(user=user)}
        return ApplicationDetailSerializer(context=context).get_can_correct_area(app)

    assert may(officer) is False  # nothing is open: the fee is unpaid
    pay_invoice(issued["world"].actor, app, "OWNER_CHANGE")
    assert may(officer) is True
    assert may(other) is False  # not their step
    verify_docs(app)
    approvals.approve(actor=officer, task=open_task(app, "verification_officer"))
    assert may(officer) is False  # decided


def test_an_approved_removal_ends_that_drivers_assignment_only(issued, person):
    vehicle = issued["reg"].vehicle
    today = timezone.localdate()
    before = list(fleet_services.selectors.current_drivers(vehicle, today))
    current = before[0]
    app = request_for(
        issued,
        ApplicationType.DRIVER_CHANGE,
        {"action": "REMOVE", "driver_person_id": str(current.driver_person_id)},
    )
    assert len(fleet_services.selectors.current_drivers(vehicle, today)) == len(before)
    finish(issued, person, app, "DRIVER_CHANGE")
    left = {
        str(a.driver_person_id) for a in fleet_services.selectors.current_drivers(vehicle, today)
    }
    assert left == {str(a.driver_person_id) for a in before} - {str(current.driver_person_id)}
    current.refresh_from_db()  # history is kept: the row is closed, not deleted
    assert not current.period.upper_inf
