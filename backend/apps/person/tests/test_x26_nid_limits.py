"""X2.6: one service for the per-NID limits of every kind, the national hub (mock and HTTP), the
fail modes, the report payload (hashes and counts only) and the row lock."""

import json
import threading
from datetime import date, timedelta
from io import StringIO
from unittest import mock

import pytest
import requests
from django.core.exceptions import ImproperlyConfigured
from django.core.management import CommandError, call_command
from django.db import connection, transaction
from django.test import override_settings

from apps.core import pii, settings_registry, settings_store
from apps.core.exceptions import BusinessRuleError
from apps.fleet.tests.factories import make_garage, make_ward, make_zone
from apps.geo.enums import GarageStatus
from apps.person import nid_limits
from apps.person.enums import LicenceStatus, NidLimitKind
from apps.person.models import DriverLicence, DriverProfile, Person
from apps.person.nid_limits import NidLimitService
from integrations.intercc import HttpInterCcRegistry, HubUnavailable, get_registry
from integrations.intercc import mock as hub

pytestmark = pytest.mark.django_db

NID = "1987654320013"
_n = iter(range(1, 100_000))


@pytest.fixture(autouse=True)
def _hub_clean():
    hub.reset()
    yield
    hub.reset()


def person_with_nid(nid: str = NID) -> Person:
    return Person.objects.create(
        name_bn="রহিম উদ্দিন", name_en="RAHIM UDDIN", date_of_birth=date(1985, 1, 1),
        gender="MALE", nid_hash=pii.nid_hash(nid), nid_last4=nid[-4:],
        nid_encrypted=pii.encrypt(nid),
    )  # fmt: skip


def licence(person: Person, *, status=LicenceStatus.ACTIVE, expiry=None) -> DriverLicence:
    profile, _ = DriverProfile.objects.get_or_create(
        person=person, defaults={"driver_no": f"DRV-T-{next(_n):06d}"}
    )
    return DriverLicence.objects.create(
        driver_profile=profile,
        licence_no=f"DL-T-{next(_n):06d}",
        issue_date=date.today(),
        expiry_date=expiry or date.today() + timedelta(days=365),
        status=status,
    )


# ------------------------------------------------------------------ settings and kinds


def test_every_kind_but_erickshaw_has_a_limit_and_a_mode_setting_admin_only():
    for kind in NidLimitKind.values:
        if kind == NidLimitKind.ERICKSHAW:
            assert settings_registry.get_def("NID_LIMIT_ERICKSHAW") is None  # MAX_REG_PER_NID
            continue
        limit = settings_registry.get_def(f"NID_LIMIT_{kind}")
        mode = settings_registry.get_def(f"NID_LIMIT_{kind}_MODE")
        assert limit is not None and limit.default == 1 and limit.group == "nid_limits"
        assert mode is not None and mode.choices == ("BLOCK", "WARN") and mode.default == "BLOCK"
        assert limit.owner == mode.owner == "DSCC"
        assert limit.permission == mode.permission == "settings.dscc.nid_limits"


def test_erickshaw_limit_is_the_regulatory_rule():
    assert nid_limits.limit_of(NidLimitKind.ERICKSHAW) == (5, "WARN")  # the seeded rule


def test_driving_counts_active_unexpired_licences_and_blocks_the_second():
    p = person_with_nid()
    assert NidLimitService.check(p, NidLimitKind.DRIVING).blocks is False
    licence(p, status=LicenceStatus.CANCELLED)  # does not count
    assert NidLimitService.check(p, NidLimitKind.DRIVING).count == 0
    licence(p)
    result = NidLimitService.check(p, NidLimitKind.DRIVING)
    assert (result.count, result.limit, result.mode) == (1, 1, "BLOCK")
    assert result.exceeds and result.blocks and not result.warns
    err = result.refusal()
    assert err.code == "NID_KIND_LIMIT_EXCEEDED" and "driving licences" in err.message_en
    # X3.2: open licence applications and licence records are parts of the count too
    assert err.data["breakdown"] == {
        "active": 1,
        "licences": 0,
        "learner_permits": 0,  # X10.3 audit (block A4): a live learner permit counts too
        "open_applications": 0,
        "other_cc": 0,
    }


def test_warn_mode_lets_it_go_on_with_a_warning():
    p = person_with_nid()
    licence(p)
    with mock.patch.object(
        settings_store,
        "get_value",
        side_effect=lambda code, on=None, default=None: {
            "NID_LIMIT_DRIVING": 1,
            "NID_LIMIT_DRIVING_MODE": "WARN",
        }.get(code, default),
    ):
        result = NidLimitService.check(p, NidLimitKind.DRIVING)
    assert result.exceeds and result.warns and not result.blocks


def test_a_raised_limit_from_the_settings_is_read_when_the_check_runs():
    p = person_with_nid()
    licence(p)
    with mock.patch.object(
        settings_store,
        "get_value",
        side_effect=lambda code, on=None, default=None: {
            "NID_LIMIT_DRIVING": 2,
            "NID_LIMIT_DRIVING_MODE": "BLOCK",
        }.get(code, default),
    ):
        assert NidLimitService.check(p, NidLimitKind.DRIVING).blocks is False


def test_garage_counts_garages_the_person_owns():
    p = person_with_nid()
    ward = make_ward(71, make_zone("Z8"))
    # X7.3: a garage is created only by a licence, so the builder gives it one. This test
    # counts the **places** the person owns, so it asks for garages without a licence (the
    # licence is counted by its own part — see the next test).
    make_garage(ward, owner=p, status=GarageStatus.CLOSED, licensed=False)  # closed: not counted
    assert NidLimitService.check(p, NidLimitKind.GARAGE).count == 0
    make_garage(ward, owner=p, status=GarageStatus.APPROVED, licensed=False)
    result = NidLimitService.check(p, NidLimitKind.GARAGE)
    assert result.count == 1 and result.blocks


def test_a_garage_licence_counts_toward_the_garage_limit():
    """X7.3: the licence is its own part of the count — a garage licence the person holds counts
    even when the place row is closed (the licence is the thing the limit is about)."""
    p = person_with_nid()
    ward = make_ward(71, make_zone("Z8"))
    make_garage(ward, owner=p, status=GarageStatus.CLOSED)

    result = NidLimitService.check(p, NidLimitKind.GARAGE)

    assert result.breakdown["licences"] == 1
    assert result.count == 1


def test_charging_and_manufacturer_count_only_other_cities_until_their_module_exists():
    p = person_with_nid()
    for kind in (NidLimitKind.CHARGING, NidLimitKind.MANUFACTURER):
        assert NidLimitService.check(p, kind).count == 0
    hub.set_count(nid_limits.national_hash(p), 1, kind="CHARGING", city="CCC")
    charging = NidLimitService.check(p, NidLimitKind.CHARGING)
    assert charging.count == 1 and charging.cities == {"CCC": 1} and charging.blocks
    assert NidLimitService.check(p, NidLimitKind.MANUFACTURER).count == 0


# ------------------------------------------------------------------ the hub


def test_other_cities_count_and_this_city_is_never_counted_twice():
    p = person_with_nid()
    digest = nid_limits.national_hash(p)
    hub.set_count(digest, 2, city="DNCC")
    hub.set_count(digest, 1, city="CCC")
    hub.set_count(digest, 4, city="DSCC")  # our own report: already in the local count
    result = NidLimitService.check(p, NidLimitKind.ERICKSHAW)
    assert result.cities == {"CCC": 1, "DNCC": 2}
    assert result.breakdown["other_cc"] == 3 and result.count == 3


def test_the_national_hash_is_not_the_local_hash_nor_the_nid():
    p = person_with_nid()
    digest = nid_limits.national_hash(p)
    assert len(digest) == 64 and int(digest, 16) >= 0
    assert digest != p.nid_hash and NID not in digest
    assert digest == pii.national_nid_hash(NID)  # same NID, same hash in every city


@override_settings(NATIONAL_NID_PEPPER="")
def test_no_national_pepper_refuses_to_hash():
    with pytest.raises(ImproperlyConfigured):
        pii.national_nid_hash(NID)


@override_settings(NATIONAL_NID_PEPPER="test-pepper-not-secret")
def test_the_national_pepper_must_differ_from_the_local_one():
    with pytest.raises(ImproperlyConfigured):
        pii.national_nid_hash(NID)


def test_hub_down_allow_goes_on_with_a_warning():
    p = person_with_nid()
    hub.set_down(True)
    result = NidLimitService.check(p, NidLimitKind.ERICKSHAW)
    assert result.hub_ok is False and result.hub_warning and not result.blocks
    assert result.as_dict()["hub_warning"] is True


@override_settings(HUB_FAIL_MODE="BLOCK")
def test_hub_down_block_refuses():
    p = person_with_nid()
    hub.set_down(True)
    result = NidLimitService.check(p, NidLimitKind.DRIVING)
    assert result.hub_blocks and result.blocks and result.count == 0
    assert result.refusal().code == "NID_HUB_UNAVAILABLE"


def test_a_citizen_gets_the_neutral_refusal_without_counts():
    p = person_with_nid()
    licence(p)
    err = NidLimitService.check(p, NidLimitKind.DRIVING).refusal(citizen=True)
    assert err.code == "CITIZEN_NEUTRAL_REFUSAL" and err.data is None
    assert "1" not in err.message_en and "DNCC" not in err.message_en


def test_a_person_without_a_nid_asks_no_hub():
    p = Person.objects.create(
        name_bn="ক", name_en="K", date_of_birth=date(1985, 1, 1), gender="MALE"
    )
    hub.set_down(True)
    assert NidLimitService.check(p, NidLimitKind.ERICKSHAW).hub_ok is True


# ------------------------------------------------------------------ report payload


def test_the_report_sends_only_hash_kind_count_and_city():
    p = person_with_nid()
    licence(p)
    sent = nid_limits.report_now(p)
    # X3.2: MANUFACTURER and CHARGING are counted (licence records, open applications) too
    assert sent == {"ERICKSHAW": 0, "DRIVING": 1, "GARAGE": 0, "MANUFACTURER": 0, "CHARGING": 0}
    digest = nid_limits.national_hash(p)
    assert len(hub.reports) == 5  # one per counted kind (X3.2: five)
    for payload in hub.reports:
        assert set(payload) == {"city", "nid_hash", "kind", "count"}
        assert payload["city"] == "DSCC" and payload["nid_hash"] == digest
    text = json.dumps(hub.reports, ensure_ascii=False)
    for private in (NID, p.nid_hash, "RAHIM", "রহিম", "1985"):
        assert private not in text


def test_the_declared_number_is_counted_but_never_reported():
    from apps.person.models import OwnerProfile

    p = person_with_nid()
    OwnerProfile.objects.create(person=p, owner_no="OWN-T-X26", declared_regs_other_cc=2)
    assert NidLimitService.check(p, NidLimitKind.ERICKSHAW).count == 2
    assert nid_limits.local_counts(p)["ERICKSHAW"] == 0


def test_report_later_is_a_no_op_while_the_hub_is_off(django_capture_on_commit_callbacks):
    p = person_with_nid()
    with django_capture_on_commit_callbacks() as callbacks:
        nid_limits.report_later(p.pk)
    assert callbacks == []


@override_settings(HUB_ENABLED=True)
def test_report_later_queues_one_task_per_person_after_commit(django_capture_on_commit_callbacks):
    p = person_with_nid()
    with mock.patch("apps.person.tasks.report_nid_counts.delay") as delay:
        with django_capture_on_commit_callbacks(execute=False) as callbacks:
            nid_limits.report_later(p.pk, p.pk, None)
        assert delay.call_count == 0  # nothing before the commit
        for callback in callbacks:
            callback()
    assert delay.call_args_list == [mock.call(str(p.pk))]


def test_the_report_task_retries_while_the_hub_is_down():
    from apps.person.tasks import report_nid_counts

    assert HubUnavailable in report_nid_counts.autoretry_for
    assert report_nid_counts.max_retries and report_nid_counts.retry_backoff


@override_settings(HUB_ENABLED=True)
def test_hub_sync_reports_everyone_with_a_nid():
    person_with_nid()
    out = StringIO()
    with mock.patch.object(HttpInterCcRegistry, "report") as report:
        call_command("hub_sync", stdout=out)
    # one report per counted kind: five since X3.2 (MANUFACTURER and CHARGING joined)
    assert report.call_count == 5 and "1 persons reported, 0 failed" in out.getvalue()


def test_hub_sync_needs_the_hub():
    with pytest.raises(CommandError):
        call_command("hub_sync")


# ------------------------------------------------------------------ the HTTP adapter


class _Resp:
    def __init__(self, status=200, body=None):
        self.status_code = status
        self._body = body

    def json(self):
        if isinstance(self._body, Exception):
            raise self._body
        return self._body


@override_settings(HUB_ENABLED=True)
def test_the_http_adapter_sends_the_key_a_timeout_and_the_hash_in_the_body_only():
    assert isinstance(get_registry(), HttpInterCcRegistry)
    body = {"city": "DSCC", "totals": {"ERICKSHAW": {"DNCC": 2, "DSCC": 1, "CCC": 0}}}
    with mock.patch(
        "integrations.intercc.http.requests.post", return_value=_Resp(200, body)
    ) as post:
        totals = HttpInterCcRegistry().totals("ab" * 32)
    assert totals == {"ERICKSHAW": {"DNCC": 2, "DSCC": 1}}
    url = post.call_args.args[0]
    assert url == "http://hub.test/api/v1/hub/totals/" and "ab" * 32 not in url
    assert post.call_args.kwargs["json"] == {"nid_hash": "ab" * 32}
    assert post.call_args.kwargs["headers"] == {"X-API-Key": "test-hub-key"}
    assert post.call_args.kwargs["timeout"] == 1.0


@override_settings(HUB_ENABLED=True)
def test_the_http_report_body_is_only_city_hash_kind_and_count():
    p = person_with_nid()
    with mock.patch(
        "integrations.intercc.http.requests.post", return_value=_Resp(200, {"ok": True})
    ) as post:
        nid_limits.report_now(p)
    digest = nid_limits.national_hash(p)
    assert post.call_count == 5  # one per counted kind (X3.2: five)
    for call in post.call_args_list:
        url, body = call.args[0], call.kwargs["json"]
        assert url == "http://hub.test/api/v1/hub/report/" and digest not in url
        assert set(body) == {"city", "nid_hash", "kind", "count"}
        assert body["nid_hash"] == digest and body["city"] == "DSCC"
        assert NID not in json.dumps(body) and "RAHIM" not in json.dumps(body)


@override_settings(HUB_ENABLED=True)
@pytest.mark.parametrize(
    "outcome",
    [
        {"side_effect": requests.Timeout("slow")},
        {"side_effect": requests.ConnectionError("down")},
        {"return_value": _Resp(401, {"detail": "no"})},
        {"return_value": _Resp(200, ValueError("html"))},
        {"return_value": _Resp(200, {"totals": "x"})},
    ],
)
def test_every_hub_failure_is_hub_unavailable_without_the_hash(outcome):
    with (
        mock.patch("integrations.intercc.http.requests.post", **outcome),
        pytest.raises(HubUnavailable) as e,
    ):
        HttpInterCcRegistry().totals("cd" * 32)
    assert "cd" * 32 not in str(e.value)


@override_settings(HUB_ENABLED=True)
def test_a_timeout_in_allow_mode_lets_the_check_go_on():
    p = person_with_nid()
    with mock.patch("integrations.intercc.http.requests.post", side_effect=requests.Timeout()):
        result = NidLimitService.check(p, NidLimitKind.ERICKSHAW)
    assert result.hub_warning and not result.blocks


@override_settings(HUB_ENABLED=True, HUB_FAIL_MODE="BLOCK")
def test_a_timeout_in_block_mode_refuses_the_reservation():
    p = person_with_nid()
    with (
        mock.patch("integrations.intercc.http.requests.post", side_effect=requests.Timeout()),
        transaction.atomic(),
        pytest.raises(BusinessRuleError) as e,
    ):
        NidLimitService.reserve(p, NidLimitKind.ERICKSHAW)
    assert e.value.code == "NID_HUB_UNAVAILABLE"


@override_settings(HUB_ENABLED=True, HUB_CACHE_SECONDS=30)
def test_totals_are_cached_briefly_under_a_key_without_the_nid():
    from django.core.cache import cache

    cache.clear()
    p = person_with_nid()
    body = {"totals": {"ERICKSHAW": {"DNCC": 1}}}
    with mock.patch(
        "integrations.intercc.http.requests.post", return_value=_Resp(200, body)
    ) as post:
        NidLimitService.check(p, NidLimitKind.ERICKSHAW)
        NidLimitService.check(p, NidLimitKind.DRIVING)
    assert post.call_count == 1
    keys = list(cache._cache.keys())  # LocMemCache in tests
    assert keys and all(NID not in k and nid_limits.national_hash(p) not in k for k in keys)
    cache.clear()


# ------------------------------------------------------------------ the lock


@pytest.mark.django_db(transaction=True)
def test_reserve_needs_a_transaction():
    p = person_with_nid()
    with pytest.raises(RuntimeError):
        NidLimitService.reserve(p, NidLimitKind.DRIVING)


def test_reserve_returns_the_result_when_allowed():
    p = person_with_nid()
    with transaction.atomic():
        result = NidLimitService.reserve(p, NidLimitKind.DRIVING)
    assert result.count == 0 and not result.blocks


@pytest.mark.django_db(transaction=True)
def test_two_parallel_reservations_for_the_last_place_only_one_wins():
    p = person_with_nid("1987654320099")
    outcomes: list[str] = []
    barrier = threading.Barrier(2)

    def go() -> None:
        try:
            barrier.wait(timeout=10)
            with transaction.atomic():
                NidLimitService.reserve(p, NidLimitKind.DRIVING)
                licence(Person.objects.get(pk=p.pk))  # written under the same lock
            outcomes.append("ok")
        except BusinessRuleError as err:
            outcomes.append(err.code)
        finally:
            connection.close()

    threads = [threading.Thread(target=go) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert sorted(outcomes) == ["NID_KIND_LIMIT_EXCEEDED", "ok"]
    assert DriverLicence.objects.filter(driver_profile__person=p).count() == 1


@override_settings(HUB_ENABLED=True, NATIONAL_NID_PEPPER="")
def test_the_system_check_refuses_the_hub_without_a_pepper():
    from apps.person.checks import national_pepper

    assert [e.id for e in national_pepper()] == ["person.E001"]
    with override_settings(NATIONAL_NID_PEPPER="test-pepper-not-secret"):
        assert [e.id for e in national_pepper()] == ["person.E002"]
    with override_settings(NATIONAL_NID_PEPPER="other", HUB_ENABLED=False):
        assert national_pepper() == []


@override_settings(HUB_ENABLED=True, HUB_FAIL_MODE="BLOK", HUB_URL="http://hub", HUB_API_KEY="k")
def test_a_mistyped_hub_fail_mode_is_a_system_error_not_a_silent_allow():
    from apps.person.checks import hub_settings

    assert [e.id for e in hub_settings()] == ["person.E003"]
    with override_settings(HUB_FAIL_MODE="block"):
        assert hub_settings() == []


@override_settings(HUB_ENABLED=True, HUB_FAIL_MODE="ALLOW")
def test_the_hub_on_needs_its_address_and_key():
    from apps.person.checks import hub_settings

    with override_settings(HUB_URL="http://hub", HUB_API_KEY=""):
        assert [e.id for e in hub_settings()] == ["person.E004"]
    with override_settings(HUB_URL="", HUB_API_KEY="k"):
        assert [e.id for e in hub_settings()] == ["person.E004"]
    with override_settings(HUB_URL="http://hub", HUB_API_KEY="k"):
        assert hub_settings() == []


def test_production_with_the_hub_off_says_so_in_the_system_checks():
    from apps.person.checks import hub_settings

    with override_settings(HUB_ENABLED=False, SETTINGS_MODULE="config.settings.prod"):
        assert [w.id for w in hub_settings()] == ["person.W001"]
    with override_settings(HUB_ENABLED=False, SETTINGS_MODULE="config.settings.test"):
        assert hub_settings() == []


@pytest.mark.parametrize("enabled", [True, False])
def test_the_nightly_job_sends_every_count_again_only_while_the_hub_is_on(enabled):
    from apps.person.tasks import hub_resync

    person_with_nid()
    with (
        override_settings(HUB_ENABLED=enabled),
        mock.patch.object(HttpInterCcRegistry, "report") as report,
    ):
        assert hub_resync() == {"sent": int(enabled), "failed": 0}
    assert bool(report.call_count) is enabled
