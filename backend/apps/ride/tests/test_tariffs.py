"""Tariff versions: draft, second person, never edited after approval, chosen by time."""

from datetime import timedelta
from decimal import Decimal

import pytest
import time_machine
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.core.models import AuditLog
from apps.ride import selectors
from apps.ride.enums import TariffStatus
from apps.ride.models import Tariff

pytestmark = pytest.mark.django_db
URL = "/api/v1/ride/admin/tariffs/"
EDIT, APPROVE = "ride.tariff.edit", "ride.tariff.approve"


def body(**kw):
    values = {
        "effective_from": (timezone.now() + timedelta(days=1)).isoformat(),
        "base_fare": "30",
        "base_km": "1",
        "per_km": "12.50",
        "min_fare": "30",
        "night_start": "22:00",
        "night_end": "06:00",
        "night_multiplier": "1.25",
        "rounding": 5,
    }
    return {**values, **kw}


def code(response):
    return response.json()["code"]


def approve(client, pk, seen=None):
    seen = seen or Tariff.objects.get(pk=pk).updated_at.isoformat()
    return client.post(f"{URL}{pk}/approve/", {"seen": seen}, format="json")


def test_one_officer_writes_and_another_approves(staff):
    writer, second = staff(EDIT, APPROVE), staff(APPROVE)
    made = writer.post(URL, body(), format="json")
    assert made.status_code == 201
    row = made.json()
    assert (row["version_no"], row["state"], row["can_approve"]) == (1, "DRAFT", False)

    refused = approve(writer, row["id"])
    assert (refused.status_code, code(refused)) == (422, "RIDE_TARIFF_SECOND_PERSON")

    assert second.get(f"{URL}{row['id']}/").json()["can_approve"] is True
    done = approve(second, row["id"])
    assert done.status_code == 200
    assert done.json()["state"] == "SCHEDULED"
    tariff = Tariff.objects.get()
    assert tariff.approved_by == second.user
    assert tariff.created_by == writer.user
    actions = AuditLog.objects.filter(entity="ride.tariff").values_list("action", flat=True)
    assert sorted(actions) == ["APPROVE", "CREATE"]


def test_whoever_last_changed_the_draft_cannot_approve_it(staff):
    writer, second = staff(EDIT), staff(EDIT, APPROVE)
    pk = writer.post(URL, body(), format="json").json()["id"]
    assert second.patch(f"{URL}{pk}/", {"base_fare": "35"}, format="json").status_code == 200
    assert code(approve(second, pk)) == "RIDE_TARIFF_SECOND_PERSON"


def test_one_person_may_do_both_when_the_setting_is_off(staff, setting):
    setting("RIDE_TARIFF_TWO_PERSON", False)
    writer = staff(EDIT, APPROVE)
    pk = writer.post(URL, body(), format="json").json()["id"]
    assert approve(writer, pk).status_code == 200


def test_an_approved_version_is_never_edited(staff, make_tariff):
    tariff = make_tariff()
    client = staff(EDIT, APPROVE)
    refused = client.patch(f"{URL}{tariff.pk}/", {"base_fare": "99"}, format="json")
    assert (refused.status_code, code(refused)) == (422, "RIDE_TARIFF_NOT_DRAFT")
    assert code(approve(client, tariff.pk)) == "RIDE_TARIFF_NOT_DRAFT"
    tariff.refresh_from_db()
    assert tariff.base_fare == Decimal("30.00")


def test_a_start_in_the_past_becomes_the_moment_of_approval(staff):
    past = (timezone.now() - timedelta(days=30)).isoformat()
    pk = staff(EDIT).post(URL, body(effective_from=past), format="json").json()["id"]
    before = timezone.now()
    done = approve(staff(APPROVE), pk).json()
    start = parse_datetime(done["effective_from"])
    assert start is not None and start >= before
    assert done["state"] == "IN_FORCE"


def test_the_version_is_chosen_by_the_time(make_tariff):
    now = timezone.now()
    old = make_tariff(effective_from=now - timedelta(days=10))
    new = make_tariff(effective_from=now + timedelta(days=2))
    make_tariff(status=TariffStatus.DRAFT, approved_at=None)
    make_tariff(status=TariffStatus.RETIRED, effective_from=now - timedelta(days=1))
    assert selectors.tariff_at(now) == old
    assert selectors.tariff_at(now + timedelta(days=3)) == new
    assert selectors.tariff_at(now - timedelta(days=11)) is None
    with time_machine.travel(new.effective_from, tick=False):
        assert selectors.tariff_at(timezone.now()) == new


def test_the_list_says_which_version_is_in_force(staff, make_tariff):
    now = timezone.now()
    make_tariff(effective_from=now - timedelta(days=10))
    make_tariff(effective_from=now - timedelta(days=5))
    make_tariff(effective_from=now + timedelta(days=5))
    rows = staff("ride.view").get(URL).json()["results"]
    assert [r["state"] for r in rows] == ["SCHEDULED", "IN_FORCE", "REPLACED"]


def test_two_versions_cannot_start_together(staff, make_tariff):
    start = timezone.now() + timedelta(days=3)
    make_tariff(effective_from=start)
    pk = staff(EDIT).post(URL, body(effective_from=start.isoformat()), format="json").json()["id"]
    assert code(approve(staff(APPROVE), pk)) == "RIDE_TARIFF_SAME_START"
    assert Tariff.objects.get(pk=pk).status == TariffStatus.DRAFT


def test_only_a_draft_or_a_coming_version_is_put_aside(staff, make_tariff):
    client = staff(EDIT)
    current = make_tariff()
    coming = make_tariff(effective_from=timezone.now() + timedelta(days=1))
    assert code(client.post(f"{URL}{current.pk}/retire/")) == "RIDE_TARIFF_CANNOT_RETIRE"
    assert client.post(f"{URL}{coming.pk}/retire/").json()["state"] == "RETIRED"
    assert code(client.post(f"{URL}{coming.pk}/retire/")) == "RIDE_TARIFF_CANNOT_RETIRE"


@pytest.mark.parametrize(
    "bad", [{"X9": "1.2"}, {"Z1": "0.1"}, {"Z1": "9"}, {"Z1": "a"}, {"Z1": "NaN"}]
)
def test_zone_multipliers_are_checked(staff, zone, bad):
    refused = staff(EDIT).post(URL, body(zone_multiplier=bad), format="json")
    assert (refused.status_code, code(refused)) == (422, "RIDE_ZONE_MULTIPLIER_INVALID")


def test_a_multiplier_of_one_is_left_out(staff, zone):
    made = staff(EDIT).post(URL, body(zone_multiplier={"Z1": "1.0"}), format="json")
    assert made.json()["zone_multiplier"] == {}


@pytest.mark.parametrize(
    "bad", [{"base_fare": "-1"}, {"rounding": 3}, {"night_multiplier": "0.9"}, {"per_km": "x"}]
)
def test_the_numbers_are_checked(staff, bad):
    assert staff(EDIT).post(URL, body(**bad), format="json").status_code == 400


def test_the_calculator_tries_a_draft_without_saving(staff, area):
    client = staff(EDIT)
    noon = "2027-01-05T12:00:00+06:00"
    by_km = client.post(
        f"{URL}calculate/", {"tariff": body(), "km": "3.1", "at": noon}, format="json"
    )
    assert by_km.status_code == 200
    assert by_km.json()["fare"] == "60.00"
    assert by_km.json()["breakdown"]["distance_fare"] == "26.25"

    ends = {"pickup": {"lat": 23.7085, "lng": 90.4125}, "drop": {"lat": 23.7265, "lng": 90.4120}}
    by_map = client.post(
        f"{URL}calculate/", {"tariff": body(), "at": noon, **ends}, format="json"
    ).json()
    assert by_map["approximate"] is True
    assert by_map["distance_m"] > 2000
    assert client.post(f"{URL}calculate/", {"tariff": body()}, format="json").status_code == 400
    assert Tariff.objects.count() == 0


@pytest.mark.parametrize(
    ("held", "method", "path", "status"),
    [
        ((), "get", "", 403),
        (("ride.view",), "get", "", 200),
        (("ride.view",), "post", "", 403),
        ((APPROVE,), "post", "", 403),
        ((EDIT,), "post", "approve/", 403),
        (("ride.view",), "post", "retire/", 403),
        (("ride.view",), "patch", "x", 403),
    ],
)
def test_who_may_do_what(staff, make_tariff, held, method, path, status):
    tariff = make_tariff(status=TariffStatus.DRAFT, approved_at=None)
    url = URL if path == "" else f"{URL}{tariff.pk}/{'' if path == 'x' else path}"
    assert getattr(staff(*held), method)(url, {}, format="json").status_code == status


def test_a_zone_officer_neither_sees_nor_writes_the_city_tariff(staff, zone, make_tariff):
    make_tariff()
    client = staff(EDIT, scope_type="OP_ZONE", scope_ids=[str(zone.pk)])
    assert client.get(URL).json()["results"] == []
    assert client.post(URL, body(), format="json").status_code == 403


def test_nobody_approves_numbers_they_did_not_see(staff):
    writer, second = staff(EDIT), staff(APPROVE)
    row = writer.post(URL, body(), format="json").json()
    seen = second.get(f"{URL}{row['id']}/").json()["updated_at"]
    writer.patch(f"{URL}{row['id']}/", {"base_fare": "90"}, format="json")
    late = approve(second, row["id"], seen)
    assert (late.status_code, code(late)) == (409, "RIDE_TARIFF_CHANGED")
    assert Tariff.objects.get().status == TariffStatus.DRAFT
    assert second.post(f"{URL}{row['id']}/approve/").status_code == 400


def test_the_version_in_force_is_found_on_its_own(staff, make_tariff):
    reader = staff(EDIT)
    assert reader.get(f"{URL}?in_force=true").json()["results"] == []
    old = make_tariff()
    make_tariff(effective_from=timezone.now() + timedelta(days=2))
    found = reader.get(f"{URL}?in_force=true").json()["results"]
    assert [r["id"] for r in found] == [str(old.pk)]


def test_the_calculator_checks_the_zones_like_a_save(staff, zone):
    for wrong in ("abc", "99"):
        tried = staff(EDIT).post(
            f"{URL}calculate/",
            {"tariff": body(zone_multiplier={"Z1": wrong}), "km": "3", "zone_code": "Z1"},
            format="json",
        )
        assert (tried.status_code, code(tried)) == (422, "RIDE_ZONE_MULTIPLIER_INVALID")


def test_who_writes_tariffs_may_read_the_landmarks(staff):
    assert staff(EDIT).get("/api/v1/ride/admin/places/").status_code == 200


@pytest.mark.django_db(transaction=True)
def test_drafts_made_at_once_get_their_own_numbers(django_user_model):
    from concurrent.futures import ThreadPoolExecutor

    from django.db import connection

    from apps.ride import services

    user = django_user_model.objects.create_user("w@dscc.local", "pw-12345-test")
    values = {**body(), "effective_from": timezone.now(), "zone_multiplier": {}}

    def make(_):
        try:
            return services.create_tariff(actor=user, **values).version_no
        finally:
            connection.close()

    with ThreadPoolExecutor(4) as pool:
        assert sorted(pool.map(make, range(4))) == [1, 2, 3, 4]
