"""RD1.2: how a driver joins (spec §3.3), the owner's side, the officers, the re-check."""

import re
from datetime import date, timedelta

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core.models import AuditLog
from apps.fleet.enums import RegistrationStatus, VehicleStatus
from apps.fleet.models import ChassisMaster, DriverAssignment, VehicleOwnership
from apps.fleet.services import open_period
from apps.fleet.tests.factories import make_person
from apps.iam.models import Otp
from apps.licensing.models import Licence
from apps.reports.tests.conftest import make_registration
from apps.ride import onboarding, tokens
from apps.ride.account_models import DriverVehicleLink, RideAccount, RideDevice, RideDriver
from integrations.sms.text import cut, with_prefix

pytestmark = pytest.mark.django_db
A = "/api/v1/ride/"
BORN = date(1990, 5, 1)
MANAGE = ("ride.view", "ride.manage_drivers")


@pytest.fixture(autouse=True)
def _world(ride_on, area, setting):
    """The module is on; the fitness check has a test of its own."""
    setting("RIDE_BLOCK_IF_FITNESS_EXPIRED", False)


@pytest.fixture
def texts(monkeypatch):
    from apps.notify import sms

    sent = []
    monkeypatch.setattr(sms, "queue", lambda **kw: sent.append(kw))
    return sent


@pytest.fixture
def clerk(django_user_model):
    return django_user_model.objects.create_user("clerk@dscc.local", "pw-12345-test")


@pytest.fixture
def people(clerk):
    driver = make_person(clerk, mobile="01712000021", date_of_birth=BORN, name_en="Rahim Mia")
    owner = make_person(clerk, mobile="01712000022", date_of_birth=BORN)
    return driver, owner


@pytest.fixture
def licence(people):
    today = timezone.localdate()
    return Licence.objects.create(
        holder_person=people[0],
        kind="DRIVING",
        licence_no="DL-2026-000021",
        valid_from=today - timedelta(days=30),
        valid_until=today + timedelta(days=300),
    )


@pytest.fixture
def reg(people, zone):
    row = make_registration(people[1], zone)
    type(row.vehicle).objects.filter(pk=row.vehicle_id).update(status=VehicleStatus.REGISTERED)
    row.vehicle.refresh_from_db()
    return row


def app_of(mobile="+8801712000020"):
    account = RideAccount.objects.create(mobile=mobile)
    device = RideDevice.objects.create(account=account, device_id="phone-1", platform="ANDROID")
    client = APIClient()
    token = tokens.open_session(device).access_token
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    client.account = account  # type: ignore[attr-defined]
    return client


def last_code(texts):
    found = re.search(r"code (\d{6})\b", texts[-1]["text"], re.IGNORECASE)
    assert found
    return found.group(1)


def ask_licence(client, number="DL-2026-000021", born=BORN):
    body = {"licence_no": number, "date_of_birth": str(born)}
    return client.post(f"{A}driver/onboard/licence/", body, format="json")


def give(client, step, code):
    return client.post(f"{A}driver/onboard/{step}/verify/", {"code": code}, format="json")


def ask_vehicle(client, reg):
    body = {"registration_no": reg.registration_no}
    return client.post(f"{A}driver/onboard/vehicle/", body, format="json")


@pytest.fixture
def driver(texts, licence):
    """A client whose licence is proved."""
    client = app_of()
    assert ask_licence(client).status_code == 204
    assert give(client, "licence", last_code(texts)).status_code == 200
    return client


@pytest.fixture
def linked(driver, texts, reg):
    assert ask_vehicle(driver, reg).status_code == 204
    assert give(driver, "vehicle", last_code(texts)).status_code == 200
    return driver


def refusal(response):
    assert response.status_code == 422, response.content
    return response.json()["code"]


# ------------------------------------------------------------------ the licence
def test_the_code_goes_to_the_mobile_of_the_licence_and_ties_the_person(texts, licence, people):
    client = app_of()
    assert client.get(f"{A}driver/status/").json()["missing"][0]["code"] == "RIDE_LICENCE_FIRST"
    ask_licence(client, "dl-২০২৬-000021")  # either script, any case
    assert texts[-1]["to_number"] == "+8801712000021"
    body = give(client, "licence", last_code(texts)).json()
    assert (body["status"], body["licence_no"]) == ("PENDING", "DL-2026-000021")
    assert {m["code"] for m in body["missing"]} == {"RIDE_DRIVER_WAITING", "RIDE_NO_VEHICLE"}
    assert all(m["message_bn"] and m["message_en"] for m in body["missing"])
    client.account.refresh_from_db()
    assert client.account.person == people[0]


def test_the_short_codes_fit_one_text(texts, licence):
    ask_licence(app_of())
    text = with_prefix(texts[-1]["text"])
    assert cut(text) == text


def test_an_unknown_licence_and_a_wrong_birth_date_get_the_same_answer(texts, licence):
    client = app_of()
    wrong = [ask_licence(client, "DL-2026-999999"), ask_licence(client, born=date(1991, 1, 1))]
    assert {r.status_code for r in wrong} == {422}
    first, second = ({**r.json(), "request_id": ""} for r in wrong)
    assert first == second
    assert first["code"] == "RIDE_LICENCE_NO_MATCH"
    assert texts == []


@pytest.mark.parametrize(
    ("change", "code"),
    [
        ({"status": "SUSPENDED"}, "RIDE_LICENCE_SUSPENDED"),
        ({"status": "EXPIRED"}, "RIDE_LICENCE_EXPIRED"),
        ({"valid_until": date(2020, 1, 1), "valid_from": date(2019, 1, 1)}, "RIDE_LICENCE_EXPIRED"),
        ({"status": "CANCELLED"}, "RIDE_LICENCE_NOT_VALID"),
    ],
)
def test_a_licence_that_is_not_in_force_is_refused_plainly(texts, licence, change, code):
    Licence.objects.filter(pk=licence.pk).update(**change)
    assert refusal(ask_licence(app_of())) == code
    assert texts == []


def test_a_licence_without_a_mobile_is_sent_to_the_office(licence, people):
    type(people[0]).objects.filter(pk=people[0].pk).update(mobile="")
    assert refusal(ask_licence(app_of())) == "RIDE_LICENCE_NO_MOBILE"


def test_five_wrong_tries_close_the_step_for_an_hour(texts, licence, settings):
    client = app_of()
    for _ in range(settings.RIDE_STEP_TRIES):
        assert refusal(ask_licence(client, born=date(1991, 1, 1))) == "RIDE_LICENCE_NO_MATCH"
    assert refusal(ask_licence(client)) == "RIDE_STEP_LOCKED"
    # the lock is on the licence too: another account cannot go on guessing its birth date
    assert refusal(ask_licence(app_of("+8801712000030"))) == "RIDE_STEP_LOCKED"


def test_five_wrong_codes_close_the_step_for_an_hour(texts, licence, settings):
    client = app_of()
    ask_licence(client)
    good = last_code(texts)
    wrong = "000000" if good != "000000" else "111111"
    for _ in range(settings.RIDE_STEP_TRIES):
        assert refusal(give(client, "licence", wrong)) == "OTP_INVALID"
    assert refusal(give(client, "licence", good)) == "RIDE_STEP_LOCKED"


def test_a_code_that_is_over_is_refused(texts, licence):
    client = app_of()
    ask_licence(client)
    Otp.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert refusal(give(client, "licence", last_code(texts))) == "OTP_INVALID"


def test_one_licence_drives_under_one_account(driver, texts):
    Otp.objects.update(created_at=timezone.now() - timedelta(hours=2))
    other = app_of("+8801712000030")
    ask_licence(other)
    taken = give(other, "licence", last_code(texts))
    assert (taken.status_code, taken.json()["code"]) == (409, "RIDE_LICENCE_IN_USE")
    assert driver.delete(f"{A}me/").status_code == 204  # the first account goes
    Otp.objects.update(created_at=timezone.now() - timedelta(hours=2))
    ask_licence(other)
    assert give(other, "licence", last_code(texts)).status_code == 200


# ------------------------------------------------------------------ the e-rickshaw
def test_the_owners_code_links_and_approves(driver, texts, reg, setting):
    assert ask_vehicle(driver, reg).status_code == 204
    text = texts[-1]
    assert text["to_number"] == "+8801712000022"
    for part in ("Rahim Mia", "DL-2026-000021", reg.plate_no_en):
        assert part in text["text"]
    # what the owner's telephone shows after the prefix and the limit
    shown = cut(with_prefix(text["text"]), text["max_chars"])
    assert shown.endswith("only if you agree.") and len(shown) <= 160
    body = give(driver, "vehicle", last_code(texts)).json()
    assert (body["status"], body["missing"]) == ("APPROVED", [])
    (car,) = body["vehicles"]
    assert (car["registration_no"], car["usable"], car["method"]) == (
        reg.registration_no,
        True,
        "OWNER_OTP",
    )
    assert car["valid_until"] == str(timezone.localdate() + timedelta(days=90))


def test_a_wrong_owner_code_links_nothing(driver, texts, reg):
    ask_vehicle(driver, reg)
    wrong = "000000" if last_code(texts) != "000000" else "111111"
    assert refusal(give(driver, "vehicle", wrong)) == "OTP_INVALID"
    assert not DriverVehicleLink.objects.exists()


def test_a_code_of_the_former_owner_is_worth_nothing(driver, texts, reg, clerk):
    ask_vehicle(driver, reg)
    code = last_code(texts)
    VehicleOwnership.objects.filter(vehicle=reg.vehicle).update(
        person=make_person(clerk, mobile="01712000023")
    )
    assert refusal(give(driver, "vehicle", code)) == "OTP_INVALID"


def test_the_queue_when_nobody_is_approved_by_rule(driver, texts, reg, setting, staff):
    setting("RIDE_DRIVER_AUTO_APPROVE", False)
    ask_vehicle(driver, reg)
    body = give(driver, "vehicle", last_code(texts)).json()
    assert (body["status"], body["missing"][0]["code"]) == ("PENDING", "RIDE_DRIVER_WAITING")
    waiting = staff(*MANAGE).get(f"{A}admin/drivers/?status=PENDING").json()
    assert [r["licence_no"] for r in waiting["results"]] == ["DL-2026-000021"]


@pytest.mark.parametrize("on", [True, False])
def test_the_registered_driver_needs_no_code_while_the_setting_allows(
    driver, texts, reg, people, setting, on
):
    setting("RIDE_SKIP_OWNER_OTP_FOR_REGISTERED_DRIVER", on)
    DriverAssignment.objects.create(
        vehicle=reg.vehicle, driver_person=people[0], shift="DAY", period=open_period()
    )
    answer = ask_vehicle(driver, reg)
    assert answer.status_code == (200 if on else 204)
    assert DriverVehicleLink.objects.filter(method="REGISTERED_DRIVER").exists() is on


def test_a_driver_who_owns_the_vehicle_needs_no_code(driver, reg, people):
    VehicleOwnership.objects.filter(vehicle=reg.vehicle).update(person=people[0])
    assert ask_vehicle(driver, reg).json()["vehicles"][0]["method"] == "OWNER_SELF"


def _suspended(reg, **_):
    type(reg).objects.filter(pk=reg.pk).update(status=RegistrationStatus.SUSPENDED)


def _unfit(setting, **_):
    setting("RIDE_BLOCK_IF_FITNESS_EXPIRED", True)


def _fined(monkeypatch, **_):
    class One:
        def exists(self):
            return True

    monkeypatch.setattr(onboarding, "unpaid_cases", lambda **kw: One())


def _far(area, **_):
    from .conftest import box

    area.boundary = box(91.0, 24.0, 91.1, 24.1)
    area.save()


def _frozen(reg, clerk, **_):
    from apps.reports.tests.conftest import make_manufacturer

    ChassisMaster.objects.create(
        manufacturer=make_manufacturer(clerk)[0],
        chassis_no="FROZEN-1",
        motor_no="FROZEN-M1",
        status="USED",
        seat_capacity=4,
        used_by_vehicle=reg.vehicle,
        frozen_at=timezone.now(),
    )


@pytest.mark.parametrize(
    ("spoil", "code"),
    [
        (_suspended, "RIDE_VEHICLE_NOT_ACTIVE"),
        (_unfit, "RIDE_VEHICLE_NOT_FIT"),
        (_fined, "RIDE_VEHICLE_FINES"),
        (_far, "RIDE_VEHICLE_AREA"),
        (_frozen, "RIDE_VEHICLE_HELD"),
    ],
)
def test_what_keeps_a_vehicle_out_at_the_start_and_before_every_shift(
    linked, reg, area, clerk, setting, monkeypatch, spoil, code
):
    me = RideDriver.objects.get()
    link = DriverVehicleLink.objects.get()
    assert onboarding.problems(me, link) == []
    spoil(reg=reg, area=area, clerk=clerk, setting=setting, monkeypatch=monkeypatch)
    assert [r.code for r in onboarding.problems(me, link)] == [code]
    assert refusal(ask_vehicle(linked, reg)) == code


def test_numbers_are_not_tried_one_after_another(driver, reg, settings):
    for n in range(settings.RIDE_STEP_TRIES):
        asked = driver.post(
            f"{A}driver/onboard/vehicle/", {"registration_no": f"NO-{n}"}, format="json"
        )
        assert refusal(asked) == "RIDE_VEHICLE_UNKNOWN"
    assert refusal(ask_vehicle(driver, reg)) == "RIDE_STEP_LOCKED"


def test_two_drivers_may_share_one_vehicle(linked, texts, reg, clerk, licence):
    Otp.objects.update(created_at=timezone.now() - timedelta(hours=2))
    second = make_person(clerk, mobile="01712000024", date_of_birth=BORN)
    Licence.objects.create(
        holder_person=second, kind="DRIVING", licence_no="DL-2",
        valid_from=licence.valid_from, valid_until=licence.valid_until,
    )  # fmt: skip
    client = app_of("+8801712000030")
    ask_licence(client, "DL-2")
    give(client, "licence", last_code(texts))
    ask_vehicle(client, reg)
    assert give(client, "vehicle", last_code(texts)).status_code == 200
    assert DriverVehicleLink.objects.filter(revoked_at=None).count() == 2


# ------------------------------------------------------------------ the re-check
def test_the_consent_ends_with_its_days_and_with_a_sale(linked, reg, clerk):
    me, link = RideDriver.objects.get(), DriverVehicleLink.objects.get()
    DriverVehicleLink.objects.update(valid_until=timezone.localdate() - timedelta(days=1))
    link.refresh_from_db()
    assert [r.code for r in onboarding.problems(me, link)] == ["RIDE_LINK_ENDED"]
    assert [r.code for r in onboarding.problems(me)] == ["RIDE_NO_VEHICLE"]
    DriverVehicleLink.objects.update(valid_until=None)
    link.refresh_from_db()
    assert onboarding.problems(me, link) == []
    VehicleOwnership.objects.filter(vehicle=reg.vehicle).update(person=make_person(clerk))
    assert [r.code for r in onboarding.problems(me, link)] == ["RIDE_LINK_ENDED"]


def test_the_licence_is_read_again(linked, licence):
    me, link = RideDriver.objects.get(), DriverVehicleLink.objects.get()
    Licence.objects.filter(pk=licence.pk).update(status="SUSPENDED")
    assert [r.code for r in onboarding.problems(me, link)] == ["RIDE_LICENCE_SUSPENDED"]


# ------------------------------------------------------------------ officers
def test_an_officer_suspends_reinstates_and_unlinks_with_a_reason(
    linked, texts, staff, django_capture_on_commit_callbacks
):
    officer, reader = staff(*MANAGE), staff("ride.view")
    pk = RideDriver.objects.get().pk
    url = f"{A}admin/drivers/{pk}/"
    detail = reader.get(url).json()
    assert detail["links"][0]["usable"] is True
    assert reader.post(f"{url}suspend/", {"reason": "abuse"}, format="json").status_code == 403
    assert officer.post(f"{url}suspend/", {"reason": "  "}, format="json").status_code == 400
    with django_capture_on_commit_callbacks(execute=True):
        done = officer.post(f"{url}suspend/", {"reason": "complaints"}, format="json")
    assert done.json()["status"] == "SUSPENDED"
    assert "suspended" in texts[-1]["text"]
    status = linked.get(f"{A}driver/status/").json()
    assert (status["missing"][0]["code"], status["reason"]) == (
        "RIDE_DRIVER_SUSPENDED",
        "complaints",
    )
    assert refusal(officer.post(f"{url}approve/", {"reason": "again"}, format="json")) == (
        "RIDE_DRIVER_STATE"
    )
    assert officer.post(f"{url}reinstate/", {"reason": "talked"}, format="json").status_code == 200
    link = detail["links"][0]["id"]
    ended = officer.post(f"{url}unlink/", {"link_id": link, "reason": "asked"}, format="json")
    assert ended.json()["links"][0]["usable"] is False
    actions = set(
        AuditLog.objects.filter(entity="ride.driver", actor_user=officer.user).values_list(
            "action", flat=True
        )
    )
    assert {"SUSPEND", "APPROVE", "UPDATE"} <= actions


def test_a_zone_officer_sees_the_drivers_of_the_zone_only(linked, staff, zone):
    from apps.geo.models import OpZone

    other = OpZone.objects.create(
        code="Z9", area_code_bn="ঙ", area_code_en="NG", name_bn="জোন ৯", name_en="Zone 9",
        colour_name_bn="সবুজ", colour_name_en="Green", colour_hex="#15803d",
    )  # fmt: skip
    mine = staff(*MANAGE, scope_type="OP_ZONE", scope_ids=[str(zone.pk)])
    theirs = staff(*MANAGE, scope_type="OP_ZONE", scope_ids=[str(other.pk)])
    assert mine.get(f"{A}admin/drivers/").json()["count"] == 1
    assert theirs.get(f"{A}admin/drivers/").json()["count"] == 0
    pk = RideDriver.objects.get().pk
    assert theirs.get(f"{A}admin/drivers/{pk}/").status_code == 404
    vehicle = DriverVehicleLink.objects.get().vehicle_id
    assert theirs.get(f"{A}admin/vehicles/{vehicle}/drivers/").status_code == 404


def test_the_counter_ends_a_consent_for_the_owner(linked, staff, zone, reg):
    counter = staff("application.create_counter", scope_type="OP_ZONE", scope_ids=[str(zone.pk)])
    url = f"{A}admin/vehicles/{reg.vehicle_id}/drivers/"
    (row,) = counter.get(url).json()
    assert row["licence_no"] == "DL-2026-000021"
    done = counter.post(url, {"link_id": row["id"], "reason": "owner at the desk"}, format="json")
    assert (done.status_code, done.json()) == (200, [])
    assert DriverVehicleLink.objects.get().revoked_by == counter.user
    assert linked.get(f"{A}driver/status/").json()["missing"][0]["code"] == "RIDE_NO_VEHICLE"
    assert staff("ride.view").post(url, {}, format="json").status_code == 403


def later():
    Otp.objects.update(created_at=timezone.now() - timedelta(hours=2))


def test_leaving_and_coming_back_does_not_undo_a_suspension(linked, texts, staff, reg):
    officer = staff(*MANAGE)
    pk = RideDriver.objects.get().pk
    officer.post(f"{A}admin/drivers/{pk}/suspend/", {"reason": "danger"}, format="json")
    assert linked.delete(f"{A}me/").status_code == 204
    later()
    again = app_of("+8801712000020")
    ask_licence(again)
    body = give(again, "licence", last_code(texts)).json()
    assert (body["status"], body["reason"]) == ("SUSPENDED", "danger")
    assert refusal(ask_vehicle(again, reg)) == "RIDE_DRIVER_SUSPENDED"


def test_a_renewed_licence_does_not_open_a_second_account(linked, texts, licence, people):
    later()
    Licence.objects.filter(pk=licence.pk).update(status="CLOSED")
    Licence.objects.create(
        holder_person=people[0], kind="DRIVING", licence_no="DL-NEW",
        valid_from=licence.valid_from, valid_until=licence.valid_until,
    )  # fmt: skip
    other = app_of("+8801712000030")
    ask_licence(other, "DL-NEW")
    assert give(other, "licence", last_code(texts)).json()["code"] == "RIDE_LICENCE_IN_USE"
    later()
    ask_licence(linked, "DL-NEW")  # the same account goes on with it
    body = give(linked, "licence", last_code(texts)).json()
    assert (body["status"], body["licence_no"]) == ("APPROVED", "DL-NEW")


def test_an_officer_refuses_and_changes_their_mind(driver, texts, reg, staff, setting):
    setting("RIDE_DRIVER_AUTO_APPROVE", False)
    ask_vehicle(driver, reg)
    give(driver, "vehicle", last_code(texts))
    me, link = RideDriver.objects.get(), DriverVehicleLink.objects.get()
    assert [r.code for r in onboarding.problems(me, link)] == ["RIDE_DRIVER_WAITING"]
    officer = staff(*MANAGE)
    url = f"{A}admin/drivers/{me.pk}/"
    for action, code in (
        ("refuse", ["RIDE_DRIVER_REFUSED"]),
        ("approve", []),
        ("suspend", ["RIDE_DRIVER_SUSPENDED"]),
    ):
        done = officer.post(f"{url}{action}/", {"reason": "because"}, format="json")
        assert done.status_code == 200
        assert [r.code for r in onboarding.problems(me, link)] == code


def test_an_officer_of_one_zone_has_no_say_in_another(
    linked, texts, staff, zone, reg, clerk, setting
):
    from apps.geo.models import OpZone

    other = OpZone.objects.create(
        code="Z9", area_code_bn="ঙ", area_code_en="NG", name_bn="জোন ৯", name_en="Zone 9",
        colour_name_bn="সবুজ", colour_name_en="Green", colour_hex="#15803d",
    )  # fmt: skip
    far = make_registration(make_person(clerk, mobile="01712000029"), zone)
    type(far.vehicle).objects.filter(pk=far.vehicle_id).update(op_zone=other)
    me = RideDriver.objects.get()
    theirs = DriverVehicleLink.objects.create(
        driver=me, vehicle=far.vehicle, method="OWNER_OTP",
        owner_person=VehicleOwnership.objects.get(vehicle=far.vehicle).person,
    )  # fmt: skip
    mine = DriverVehicleLink.objects.get(vehicle=reg.vehicle)
    officer = staff(*MANAGE, scope_type="OP_ZONE", scope_ids=[str(zone.pk)])
    url = f"{A}admin/drivers/{me.pk}/"
    assert [row["id"] for row in officer.get(url).json()["links"]] == [str(mine.pk)]

    def unlink(link):
        body = {"link_id": str(link.pk), "reason": "asked"}
        return officer.post(f"{url}unlink/", body, format="json")

    assert unlink(theirs).status_code == 404
    assert unlink(mine).status_code == 200  # the answer comes although the driver leaves the zone
    assert officer.get(url).status_code == 404


def test_the_owners_code_ends_with_its_time_and_the_owner_is_not_flooded(
    driver, texts, reg, settings
):
    ask_vehicle(driver, reg)
    for _ in range(settings.RIDE_STEP_TRIES + 1):  # too soon: nothing is sent, nothing counted
        assert refusal(ask_vehicle(driver, reg)) == "OTP_TOO_SOON"
    Otp.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert refusal(give(driver, "vehicle", last_code(texts))) == "OTP_INVALID"
    for _ in range(settings.RIDE_STEP_TRIES - 1):
        later()
        assert ask_vehicle(driver, reg).status_code == 204
    later()
    assert refusal(ask_vehicle(driver, reg)) == "RIDE_STEP_LOCKED"


@pytest.mark.parametrize("days", [0, 7])
def test_the_consent_lasts_as_the_setting_says(driver, texts, reg, setting, days):
    setting("RIDE_VEHICLE_LINK_DAYS", days)
    ask_vehicle(driver, reg)
    give(driver, "vehicle", last_code(texts))
    until = DriverVehicleLink.objects.get().valid_until
    assert until == (timezone.localdate() + timedelta(days=days) if days else None)


def test_nobody_is_approved_with_an_e_rickshaw_that_became_unfit(driver, texts, reg, clerk):
    ask_vehicle(driver, reg)
    _frozen(reg, clerk)
    assert give(driver, "vehicle", last_code(texts)).json()["status"] == "PENDING"


def test_no_driver_joins_while_the_module_is_off(driver, texts, reg, setting):
    setting("RIDE_ENABLED", False)
    assert refusal(ask_vehicle(driver, reg)) == "RIDE_OFF"


# ------------------------------------------------------------------ the owner
def test_the_owner_sees_and_removes_their_drivers(linked, people, reg, django_user_model):
    def citizen(person, n):
        user = django_user_model.objects.create_user(
            f"c{n}@example.com", "pw-12345-test", user_type="CITIZEN", person=person
        )
        client = APIClient()
        client.force_authenticate(user)
        return client

    url = f"/api/v1/citizen/vehicles/{reg.vehicle_id}/ride-drivers/"
    owner, stranger = citizen(people[1], 1), citizen(people[0], 2)
    (row,) = owner.get(url).json()
    assert row["driver_name_en"] == "Rahim Mia"
    assert stranger.get(url).status_code == 404
    assert stranger.delete(f"{url}{row['id']}/").status_code == 404
    assert owner.delete(f"{url}{row['id']}/").status_code == 204
    assert owner.get(url).json() == []
    assert owner.delete(f"{url}{row['id']}/").status_code == 404
    assert DriverVehicleLink.objects.get().revoke_reason == "removed by the owner"


def test_no_number_is_logged(texts, licence, reg, caplog):
    caplog.set_level("DEBUG")
    client = app_of()
    ask_licence(client)
    give(client, "licence", last_code(texts))
    ask_vehicle(client, reg)
    for secret in ("1712000021", "1712000022", licence.licence_no, last_code(texts)):
        assert secret not in caplog.text
