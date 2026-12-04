"""R3.3: the "Verify NID" check against the mock NID portal: adapter, service, API, privacy."""

import json
from unittest import mock

import pytest
import requests
from django.test import override_settings
from rest_framework.test import APIClient

from apps.core import pii
from apps.core.models import AuditLog
from apps.person import services
from apps.person.enums import NidVerifyStatus
from apps.person.models import NidCheck
from apps.person.tests.factories import make_person
from integrations.nid import MockNidPortalChecker, NidServiceUnavailable

pytestmark = pytest.mark.django_db


@pytest.fixture
def actor(django_user_model):
    return django_user_model.objects.create_user("c@dscc.local", "pw-12345-test", user_type="STAFF")


@pytest.fixture
def staff(django_user_model, grant):
    n = {"i": 0}

    def make(*codes):
        n["i"] += 1
        user = django_user_model.objects.create_user(
            f"n{n['i']}@dscc.local", "pw-12345-test", user_type="STAFF"
        )
        if codes:
            grant(user, *codes)
        return user

    return make


def api(user) -> APIClient:
    c = APIClient()
    c.force_authenticate(user)
    return c


class FakeResponse:
    def __init__(self, status=200, body=None):
        self.status_code = status
        self._body = body if body is not None else {}

    def json(self):
        if isinstance(self._body, Exception):
            raise self._body
        return self._body


def portal(result="VERIFIED", matched=(), mismatched=()):
    return FakeResponse(
        200,
        {
            "result": result,
            "matched": list(matched),
            "mismatched": list(mismatched),
            "checked_at": "2026-11-24T10:00:00+00:00",
        },
    )


def patched(response):
    return mock.patch("integrations.nid.mock.requests.post", return_value=response)


# ------------------------------------------------------------------ adapter


def test_the_adapter_sends_the_key_and_the_nid_only_in_the_body():
    with patched(portal("VERIFIED", ["name_en"])) as post:
        out = MockNidPortalChecker().check("9990000000001", {"name_en": "A", "mother_name": ""})
    url = post.call_args.args[0]
    assert url == "http://nidmock.test/api/v1/verify/" and "9990000000001" not in url
    assert post.call_args.kwargs["headers"] == {"X-API-Key": "test-key"}
    assert post.call_args.kwargs["json"] == {"nid": "9990000000001", "name_en": "A"}
    assert post.call_args.kwargs["timeout"] == 1
    assert out.result == "VERIFIED" and out.matched == ("name_en",) and out.provider == "mock"


@pytest.mark.parametrize(
    "outcome",
    [
        requests.Timeout("slow"),
        requests.ConnectionError("down"),
        FakeResponse(500),
        FakeResponse(401),
        FakeResponse(200, ValueError("not json")),
        FakeResponse(200, {"nothing": 1}),
        FakeResponse(200, {"result": "MAYBE"}),
    ],
)
def test_a_slow_broken_or_nonsense_answer_is_service_unavailable(outcome):
    kwargs = (
        {"side_effect": outcome} if isinstance(outcome, Exception) else {"return_value": outcome}
    )
    with (
        mock.patch("integrations.nid.mock.requests.post", **kwargs),
        pytest.raises(NidServiceUnavailable),
    ):
        MockNidPortalChecker().check("9990000000001", {})


# ------------------------------------------------------------------ service


def test_a_verified_check_is_recorded_and_fills_the_nid_checked_mark(actor):
    person = make_person(actor)
    assert person.nid_verify_status == NidVerifyStatus.UNVERIFIED
    with patched(portal("VERIFIED", ["name_en", "date_of_birth"])):
        out = services.check_nid(actor=actor, person=person)
    assert out["result"] == "VERIFIED" and out["person_id"] == str(person.pk)
    person.refresh_from_db()
    assert person.nid_verify_status == NidVerifyStatus.API_VERIFIED
    assert person.nid_verified_by == actor and person.nid_verified_at
    row = NidCheck.objects.get(person=person)
    assert row.result == "VERIFIED" and row.matched == ["name_en", "date_of_birth"]
    assert row.checked_by == actor and row.provider == "mock"


def test_a_partial_check_keeps_the_field_names_but_not_the_values_and_changes_no_status(actor):
    person = make_person(actor)
    detail = [{"field": "name_en", "submitted": "RAHIM UDDIN", "on_record": "Secret Name"}]
    with patched(portal("PARTIAL", ["date_of_birth"], detail)):
        out = services.check_nid(actor=actor, person=person)
    assert out["result"] == "PARTIAL" and out["mismatched"] == detail  # shown once to the officer
    row = NidCheck.objects.get(person=person)
    assert row.mismatched == [{"field": "name_en"}]
    stored = json.dumps([row.matched, row.mismatched])
    audit = json.dumps(list(AuditLog.objects.filter(entity="person.nid_check").values("after")))
    assert "Secret Name" not in stored + audit and "RAHIM" not in stored + audit
    person.refresh_from_db()
    assert person.nid_verify_status == NidVerifyStatus.UNVERIFIED


def test_not_found_and_blocked_are_recorded_and_never_block_anything(actor):
    person = make_person(actor)
    for result in ("NOT_FOUND", "BLOCKED"):
        with patched(portal(result)):
            assert services.check_nid(actor=actor, person=person)["result"] == result
    assert NidCheck.objects.filter(person=person).count() == 2
    person.refresh_from_db()
    assert person.nid_verify_status == NidVerifyStatus.UNVERIFIED


def test_a_manual_verification_is_not_overwritten(actor):
    person = make_person(actor)
    type(person).objects.filter(pk=person.pk).update(
        nid_verify_status=NidVerifyStatus.MANUAL_VERIFIED
    )
    with patched(portal("VERIFIED")):
        services.check_nid(actor=actor, person=person)
    person.refresh_from_db()
    assert person.nid_verify_status == NidVerifyStatus.MANUAL_VERIFIED


def test_an_unreachable_service_stores_nothing_and_says_try_again(actor):
    person = make_person(actor)
    with (
        mock.patch(
            "integrations.nid.mock.requests.post", side_effect=requests.Timeout("secret detail")
        ),
        pytest.raises(Exception) as e,
    ):
        services.check_nid(actor=actor, person=person)
    assert getattr(e.value, "code", "") == "NID_SERVICE_UNAVAILABLE"
    assert "secret detail" not in str(e.value) and not NidCheck.objects.exists()


def test_no_nid_and_a_switched_off_check_are_refused(actor):
    nameless = make_person(actor, nid=None)
    with pytest.raises(Exception) as e:
        services.check_nid(actor=actor, person=nameless)
    assert e.value.code == "NID_NOT_SET"
    person = make_person(actor)
    with override_settings(NID_VERIFY_PROVIDER="off"), pytest.raises(Exception) as e:
        services.check_nid(actor=actor, person=person)
    assert e.value.code == "NID_CHECK_DISABLED"


def test_the_decrypted_nid_is_what_is_sent(actor):
    person = make_person(actor)
    plain = pii.decrypt(bytes(person.nid_encrypted))
    with patched(portal("VERIFIED")) as post:
        services.check_nid(actor=actor, person=person)
    assert post.call_args.kwargs["json"]["nid"] == plain
    assert post.call_args.kwargs["json"]["date_of_birth"] == "1990-05-01"


# ------------------------------------------------------------------ API and permissions


def test_the_person_endpoint_needs_person_nid_verify(actor, staff):
    person = make_person(actor)
    url = f"/api/v1/person/persons/{person.pk}/nid-check/"
    reader = staff("page.owners", "page.drivers")
    assert api(reader).post(url).status_code == 403
    checker = staff("page.owners", "person.nid_verify")
    with patched(portal("VERIFIED")):
        done = api(checker).post(url)
    assert done.status_code == 200 and done.json()["result"] == "VERIFIED"
    history = api(reader).get(f"/api/v1/person/persons/{person.pk}/nid-checks/").json()
    assert [h["result"] for h in history] == ["VERIFIED"]
    assert "mismatched" in history[0] and "on_record" not in json.dumps(history)
    with mock.patch("integrations.nid.mock.requests.post", side_effect=requests.Timeout):
        failed = api(checker).post(url)
    assert failed.status_code == 422 and failed.json()["code"] == "NID_SERVICE_UNAVAILABLE"


def test_the_default_roles_that_may_press_verify_nid():
    from apps.iam.registry import DEFAULT_ROLES

    holders = {r.code for r in DEFAULT_ROLES if "person.nid_verify" in r.permissions}
    assert holders == {
        "super_admin",
        "dscc_admin",
        "cro",
        "verification_officer",
        "officer",
        "data_entry_operator",
        # the licence verification officer runs the NID check on a driving application
        # (the X6 audit: the check must run on the submit, and the officer sees it)
        "licence_verification_officer",
    }


def test_the_wizard_check_compares_what_was_typed_and_stores_nothing(staff):
    operator = staff("application.create_counter", "person.nid_verify")
    url = "/api/v1/workflow/wizard/nid-check/"
    body = {"nid": "9990000000123", "name_en": "Typed Name", "date_of_birth": "1990-01-01"}
    detail = [{"field": "name_en", "submitted": "Typed Name", "on_record": "Other"}]
    with patched(portal("PARTIAL", [], detail)) as post:
        out = api(operator).post(url, body, format="json")
    assert out.status_code == 200 and out.json()["result"] == "PARTIAL"
    assert post.call_args.kwargs["json"]["date_of_birth"] == "1990-01-01"
    assert not NidCheck.objects.exists()
    assert api(operator).post(url, {"name_en": "x"}, format="json").status_code == 400
    bad = api(operator).post(url, {"nid": "12"}, format="json")
    assert bad.status_code == 422 and bad.json()["code"] == "NID_INVALID_FORMAT"
    plain = staff("application.create_counter")
    assert api(plain).post(url, body, format="json").status_code == 403
