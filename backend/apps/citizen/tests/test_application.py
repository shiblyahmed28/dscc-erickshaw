from datetime import date

import pytest
from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings

from apps.finance.models import FeeType
from apps.fleet.models import Vehicle, VehicleGarage, VehicleOwnership
from apps.geo.models import Garage
from apps.person.models import Person
from apps.person.tests.factories import fake_nid
from apps.workflow.models import Application, ApplicationEvent
from apps.workflow.tests import factories as f

from .conftest import api, my_file

pytestmark = pytest.mark.django_db
C = "/api/v1/citizen/"


def profile_payload(**over):
    return f.person_input(nid=fake_nid(), mobile="01712344521", **over)


@pytest.fixture
def citizen(make_citizen):
    user = make_citizen()
    r = api(user).put(C + "me/profile/", profile_payload(), format="json")
    assert r.status_code == 201, r.content
    user.refresh_from_db()
    return user


def documents(user, *, with_nid=True, regularise=False):
    items = [{"key": "photo", "file_id": str(my_file(user, mime="image/png").pk)} for _ in range(2)]
    items.append({"key": "signature", "file_id": str(my_file(user, mime="image/png").pk)})
    if with_nid:
        items.insert(0, {"key": "nid_copy", "file_id": str(my_file(user).pk)})
    if regularise:  # X1.4: the paper only a vehicle already on the road needs
        items.append({"key": "vehicle_proof", "file_id": str(my_file(user).pk)})
    return {"receipt_no": "", "items": items}


def fill(c, app_id, world, user, **over):
    data = {
        "vehicle": f.vehicle_new(world.model.pk, claim_user=user),
        "zone_garage": f.zone_garage(world.zone),
        "drivers": {"drivers": []},
        "documents": documents(
            user, regularise=Application.objects.get(pk=app_id).type == "REGULARISE"
        ),
        "declaration": {"signed": True},
    }
    data.update(over)
    for step, body in data.items():
        r = c.put(f"{C}applications/{app_id}/steps/{step}/", body, format="json")
        assert r.status_code == 200, (step, r.json())
        assert r.json()["errors"] == [], (step, r.json()["errors"])


def start(user, type="NEW", *, buy=True):
    """A draft with the basic details (from the profile); ``buy`` pays its form fee (test mode) so
    Form-1 opens. With no form fee active the form is bought at once."""
    r = api(user).post(C + "applications/", {"type": type}, format="json")
    assert r.status_code == 201, r.content
    app_id, body = r.json()["id"], r.json()
    if buy and body["state"] == "DRAFT":
        paid = api(user).post(f"{C}applications/{app_id}/mock-pay-form-fee/")
        assert paid.status_code == 200, paid.content
        body = paid.json()
    return app_id, body


@pytest.fixture(autouse=True)
def _clear_cache():
    cache.clear()
    yield
    cache.clear()


def test_a_draft_needs_a_profile_and_has_no_number_until_the_form_fee_is_paid(
    make_citizen, citizen
):
    r = api(make_citizen()).post(C + "applications/", {"type": "NEW"}, format="json")
    assert r.status_code == 422 and r.json()["code"] == "PROFILE_INCOMPLETE"
    app_id, draft = start(citizen, buy=False)
    assert draft["state"] == "DRAFT" and draft["application_no"] == "" and draft["can_edit"] is True
    assert draft["basic"]["mobile"] == "+8801712344521" and draft["basic"]["name_bn"]
    fee = draft["form_fee"]
    assert (fee["status"], fee["amount"], fee["ref"]) == ("DUE", "100.00", None)  # VAT-free
    assert fee["invoice_no"].startswith("INV-") and fee["invoice_id"]
    assert [ln.code for ln in Application.objects.get(pk=app_id).invoices.get().lines.all()] == [
        "FORM"
    ]
    assert "flags" not in draft and "assisted_by_name" not in draft
    assert Application.objects.get(pk=draft["id"]).channel == "ONLINE"
    # Form-1 is not open until the form is bought
    r = api(citizen).put(f"{C}applications/{app_id}/steps/vehicle/", {}, format="json")
    assert r.status_code == 422 and r.json()["code"] == "FORM_NOT_BOUGHT"


def test_paying_the_form_fee_issues_the_number_and_opens_form_one_with_the_owner_done(citizen):
    app_id, bought = start(citizen)
    assert bought["state"] == "FORM_BOUGHT" and bought["application_no"].startswith("APP-")
    assert bought["form_fee"]["status"] == "PAID" and bought["form_fee"]["ref"].startswith("PAY-")
    assert bought["steps"]["owner"]["valid"] is True
    assert bought["form_data"]["owner"]["person_id"] == str(citizen.person_id)
    assert bought["form_purchase"]["source"] == "ONLINE" and bought["form_purchase"]["receipt_id"]
    detail = api(citizen).get(f"{C}applications/{app_id}/").json()
    assert detail["application_no"] == bought["application_no"]
    # the basic details can still be edited, and are checked
    ok = api(citizen).put(
        f"{C}applications/{app_id}/basic/",
        {"name_en": "RAHIM U.", "mobile": "01812345678"},
        format="json",
    )
    assert ok.status_code == 200 and ok.json()["basic"]["name_en"] == "RAHIM U."
    bad = api(citizen).put(
        f"{C}applications/{app_id}/basic/", {"name_en": "X", "mobile": "123"}, format="json"
    )
    assert bad.status_code == 422 and bad.json()["code"] == "FORM_BASIC_MOBILE_INVALID"


def test_the_owner_is_always_the_citizen_whatever_the_client_sends(
    citizen, world, django_user_model
):
    app_id, _ = start(citizen)
    other = Person.objects.exclude(pk=citizen.person_id).first()
    r = api(citizen).put(
        f"{C}applications/{app_id}/steps/owner/",
        {
            "mode": "existing",
            "person_id": str(other.pk) if other else "00000000-0000-0000-0000-000000000000",
        },
        format="json",
    )
    assert r.status_code == 200 and r.json()["valid"] is True
    owner = r.json()["application"]["form_data"]["owner"]
    assert owner["person_id"] == str(citizen.person_id)


def test_full_online_flow_buys_the_form_first_then_submits_form_one(citizen, world):
    c = api(citizen)
    app_id, bought = start(citizen)
    assert bought["state"] == "FORM_BOUGHT"
    fill(c, app_id, world, citizen)
    assert not Vehicle.objects.exists()  # nothing is created before Form-1 is submitted
    confirm = c.post(f"{C}applications/{app_id}/submit/")
    assert confirm.status_code == 200, confirm.content
    done = confirm.json()
    assert (
        # no policy is seeded here: the submitted application waits for an officer by hand
        done["state"] == "UNDER_DSCC_VERIFICATION"
        # the decision clock starts with the registration fee, not with the submit (X11, I-50)
        and done["sla_due_on"] is None
        and done["form_fee"]["status"] == "PAID"
        and done["form_fee"]["amount"] == "100.00"  # the form fee only: nothing else at submit
    )
    assert done["form_fee"]["ref"].startswith("PAY-")  # the payment number (P4.2)

    app = Application.objects.get(pk=app_id)
    assert app.applicant_person_id == citizen.person_id and app.channel == "ONLINE"
    assert "CITIZEN_LINK_UNVERIFIED" in app.flags
    vehicle = Vehicle.objects.get()
    ownership = VehicleOwnership.objects.get(vehicle=vehicle)
    assert ownership.person_id == citizen.person_id and ownership.period.upper is None
    # X2.2: a garage is only picked, so the form creates none; the vehicle takes the picked one
    assert Garage.objects.count() == 1 and Garage.objects.get().status == "APPROVED"
    assert VehicleGarage.objects.filter(
        vehicle=vehicle, garage=world.garage, is_primary=True
    ).exists()
    assert ApplicationEvent.objects.filter(application=app, event="SUBMITTED").count() == 1
    vehicles = c.get(C + "vehicles/").json()
    assert [v["chassis_no"] for v in vehicles] == [vehicle.chassis_no] and vehicles[0][
        "registration"
    ] is None


def test_without_an_active_fee_the_form_is_bought_at_once_and_submit_needs_no_payment(
    citizen, world
):
    FeeType.objects.filter(code__in=["FORM", "REG_2P", "REG_4P"]).update(is_active=False)
    from django.core.cache import cache as c2

    c2.clear()
    c = api(citizen)
    app_id, _ = start(citizen)
    fill(c, app_id, world, citizen)
    r = c.post(f"{C}applications/{app_id}/submit/")
    assert (
        r.status_code == 200
        and r.json()["state"] == "UNDER_DSCC_VERIFICATION"
        and r.json()["form_fee"] is None
    )
    assert Application.objects.get(pk=app_id).application_no.startswith("APP-")  # number at once
    assert api(citizen).post(f"{C}applications/{app_id}/mock-pay-form-fee/").status_code == 422


@override_settings(PAYMENT_MODE="live")
def test_the_mock_payment_does_not_exist_outside_mock_mode(citizen, world):
    app_id, _ = start(citizen, buy=False)
    r = api(citizen).post(f"{C}applications/{app_id}/mock-pay-form-fee/")
    assert r.status_code == 404
    assert Application.objects.get(pk=app_id).state == "DRAFT"


def test_mock_pay_needs_a_form_whose_fee_is_not_paid_yet(citizen):
    app_id, _ = start(citizen)  # already bought
    r = api(citizen).post(f"{C}applications/{app_id}/mock-pay-form-fee/")
    assert r.status_code == 422 and r.json()["code"] == "FORM_FEE_NOT_DUE"


def test_confirming_an_incomplete_draft_names_the_failing_steps(citizen):
    app_id, _ = start(citizen)
    r = api(citizen).post(f"{C}applications/{app_id}/submit/")
    assert r.status_code == 422 and r.json()["code"] == "STEP_INVALID"
    assert {"vehicle", "zone_garage", "documents", "declaration"} <= set(r.json()["data"]["steps"])


def test_drivers_are_optional_online_and_the_owner_can_drive_themselves(citizen, world):
    c = api(citizen)
    app_id, _ = start(citizen)
    fill(c, app_id, world, citizen, drivers={"drivers": [{"shift": "DAY", "who": "owner"}]})
    done = c.post(f"{C}applications/{app_id}/submit/").json()
    assert done["state"] == "UNDER_DSCC_VERIFICATION"  # submitted (no policy seeded here)
    from apps.fleet.models import DriverAssignment

    assert DriverAssignment.objects.get().driver_person_id == citizen.person_id


def test_the_counter_does_not_require_a_driver_either(world):
    """X2.2: a driver is optional on both channels (it used to be required at the counter)."""
    from apps.workflow import services

    app = world.draft()
    _, result = services.save_step(
        actor=world.actor, application=app, step="drivers", data={"drivers": []}
    )
    assert result.errors == []


def test_online_documents_do_not_need_the_counter_receipt_or_the_signed_paper_form(citizen, world):
    app_id, _ = start(citizen)
    r = api(citizen).put(
        f"{C}applications/{app_id}/steps/documents/", documents(citizen), format="json"
    )
    assert r.json()["valid"] is True
    missing = api(citizen).put(
        f"{C}applications/{app_id}/steps/documents/",
        documents(citizen, with_nid=False),
        format="json",
    )
    assert [e["code"] for e in missing.json()["errors"]] == ["DOCUMENT_MISSING"]


def test_a_citizen_cannot_attach_another_citizens_file(citizen, make_citizen, world):
    other = make_citizen()
    app_id, _ = start(citizen)
    docs = documents(citizen)
    docs["items"][0]["file_id"] = str(my_file(other).pk)
    r = api(citizen).put(f"{C}applications/{app_id}/steps/documents/", docs, format="json")
    assert r.json()["valid"] is False and r.json()["errors"][0]["code"] == "DOCUMENT_FILE_INVALID"


def test_a_citizen_may_only_pick_an_approved_garage(citizen, world):
    world.garage.status = "PENDING"
    world.garage.save()
    app_id, _ = start(citizen)
    body = f.zone_garage(world.zone, garage=world.garage)
    r = api(citizen).put(f"{C}applications/{app_id}/steps/zone_garage/", body, format="json")
    assert r.json()["valid"] is False
    world.garage.status = "APPROVED"
    world.garage.save()
    ok = api(citizen).put(f"{C}applications/{app_id}/steps/zone_garage/", body, format="json")
    assert ok.json()["valid"] is True
    listed = api(citizen).get(C + "garages/approved/").json()
    assert [g["garage_no"] for g in listed] == [world.garage.garage_no]


def test_lookups_for_the_wizard_are_open_to_citizens(citizen, world):
    zones = api(citizen).get(C + "zones/")
    models = api(citizen).get(C + "models/")
    wards = api(citizen).get(C + "wards/")
    assert zones.status_code == 200 and models.status_code == 200 and wards.status_code == 200
    assert [z["code"] for z in zones.json()] == [world.zone.code]


def test_withdraw_works_until_the_fitness_fee_is_paid_and_needs_a_reason(citizen, world):
    """W5.1: a draft, and a submitted application still waiting for its fitness fee."""
    for cmd in ("seed_permissions", "seed_roles", "seed_policies"):
        call_command(cmd, verbosity=0)
    c = api(citizen)
    app_id, _ = start(citizen, buy=False)  # an unpaid draft may be withdrawn too
    assert (
        c.post(f"{C}applications/{app_id}/withdraw/", {"reason": ""}, format="json").status_code
        == 400
    )
    r = c.post(f"{C}applications/{app_id}/withdraw/", {"reason": "Changed my mind"}, format="json")
    assert r.status_code == 200 and r.json()["state"] == "WITHDRAWN"
    assert (
        c.put(f"{C}applications/{app_id}/steps/vehicle/", {}, format="json").status_code == 404
    )  # no longer a draft

    second, _ = start(citizen)
    fill(c, second, world, citizen)
    paid = c.post(f"{C}applications/{second}/submit/").json()
    assert paid["state"] == "FITNESS_FEE_DUE" and paid["can_withdraw"] is True
    ok = c.post(f"{C}applications/{second}/withdraw/", {"reason": "Sold it"}, format="json")
    assert ok.status_code == 200 and ok.json()["state"] == "WITHDRAWN"
    ev = ApplicationEvent.objects.filter(application_id=second, event="WITHDRAWN").first()
    assert ev is not None and ev.data["reason"] == "Sold it"


def test_withdraw_is_refused_once_review_has_started(citizen, world):
    c = api(citizen)
    app_id, _ = start(citizen)
    Application.objects.filter(pk=app_id).update(state="UNDER_DSCC_VERIFICATION")
    r = c.post(f"{C}applications/{app_id}/withdraw/", {"reason": "x"}, format="json")
    assert r.status_code == 422 and r.json()["code"] == "WITHDRAW_NOT_ALLOWED"


def test_the_timeline_shows_only_citizen_safe_events_and_never_officer_names(
    citizen, world, django_user_model
):
    c = api(citizen)
    app_id, _ = start(citizen)
    fill(c, app_id, world, citizen)
    c.post(f"{C}applications/{app_id}/submit/")
    officer = django_user_model.objects.create_user(
        "o@dscc.local", "pw-12345-test", user_type="STAFF", full_name_en="Officer Secret"
    )
    app = Application.objects.get(pk=app_id)
    from apps.workflow.services import record_event

    record_event(application=app, event="COMMENT", actor=officer, data={"note": "internal remark"})
    record_event(application=app, event="APPROVED", actor=officer, data={})
    r = c.get(f"{C}applications/{app_id}/timeline/")
    assert r.status_code == 200
    events = [e["event"] for e in r.json()]
    assert (
        events[:3] == ["CREATED", "FORM_BOUGHT", "SUBMITTED"]
        and "APPROVED" in events
        and "COMMENT" not in events
    )
    text = r.content.decode()
    assert "Officer Secret" not in text and "internal remark" not in text
    by = {e["event"]: e["by"] for e in r.json()}
    assert by["SUBMITTED"] == "you" and by["APPROVED"] == "office"
    # Rule 4(3), W7.1: the decision clock starts with the registration fee, so the submit of a
    # registration promises no date (X11, I-50; before, it showed one counted from the submit)
    assert "sla_due_on" not in next(e for e in r.json() if e["event"] == "SUBMITTED")


def test_five_new_drafts_a_day_then_429(citizen):
    codes = [
        api(citizen).post(C + "applications/", {"type": "NEW"}, format="json").status_code
        for _ in range(6)
    ]
    assert codes[:5] == [201] * 5 and codes[5] == 429


def test_regularise_applications_use_the_same_flow(citizen, world):
    c = api(citizen)
    app_id, draft = start(citizen, "REGULARISE")
    assert draft["type"] == "REGULARISE"
    fill(c, app_id, world, citizen)
    assert c.post(f"{C}applications/{app_id}/submit/").json()["state"] == "UNDER_DSCC_VERIFICATION"
    assert date.today().year >= 2026
