import pytest

from apps.core.models import AuditLog
from apps.person.models import Person
from apps.person.tests.factories import fake_nid, make_person
from apps.workflow.tests.factories import person_input

from .conftest import api

pytestmark = pytest.mark.django_db
URL = "/api/v1/citizen/me/profile/"


def payload(**over):
    base = person_input(
        nid=fake_nid(), mobile="01712344521", father_name="আব্দুল", mother_name="ফাতেমা"
    )
    base.update(over)
    return base


def test_a_new_citizen_creates_and_links_a_person_without_leaking_the_nid(make_citizen):
    user = make_citizen()
    body = payload()
    r = api(user).put(URL, body, format="json")
    assert r.status_code == 201, r.content
    user.refresh_from_db()
    person = Person.objects.get(pk=user.person_id)
    assert person.name_bn == body["name_bn"] and user.person_link_verified is False
    assert r.json()["nid"] == body["nid"]  # their own NID, in full (ADR-X01)
    row = AuditLog.objects.get(entity="iam.user", entity_id=str(user.pk))
    assert (
        row.after is not None
        and row.after["link"] == "created"
        and body["nid"] not in repr(row.after)
    )
    again = api(user).put(URL, payload(), format="json")
    assert again.status_code == 422 and again.json()["code"] == "PROFILE_ALREADY_LINKED"
    me = api(user).get("/api/v1/citizen/me/").json()
    assert (
        me["profile_complete"] is True
        and me["link_verified"] is False
        and me["identity_locked"] is False
    )


def test_an_existing_unlinked_person_with_matching_birth_date_is_linked_not_overwritten(
    make_citizen, django_user_model
):
    staff = django_user_model.objects.create_user(
        "s@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    nid = fake_nid()
    person = make_person(staff, nid=nid, name_bn="অফিসের নাম", date_of_birth="1988-03-12")
    user = make_citizen()
    r = api(user).put(
        URL, payload(nid=nid, name_bn="অন্য নাম", date_of_birth="1988-03-12"), format="json"
    )
    assert r.status_code == 201
    user.refresh_from_db()
    person.refresh_from_db()
    assert user.person_id == person.pk and user.person_link_verified is False
    assert person.name_bn == "অফিসের নাম"  # the office record is not changed by a sign-up
    row = AuditLog.objects.get(entity="iam.user", entity_id=str(user.pk))
    assert row.after is not None and row.after["link"] == "linked"


def test_every_refusal_is_the_same_neutral_answer(make_citizen, django_user_model):
    staff = django_user_model.objects.create_user(
        "s2@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    nid = fake_nid()
    make_person(staff, nid=nid, date_of_birth="1988-03-12")
    # wrong birth date for a known NID
    wrong_dob = api(make_citizen()).put(
        URL, payload(nid=nid, date_of_birth="1990-01-01"), format="json"
    )
    # the NID is already linked to another account
    owner = make_citizen()
    assert (
        api(owner).put(URL, payload(nid=nid, date_of_birth="1988-03-12"), format="json").status_code
        == 201
    )
    taken = api(make_citizen()).put(
        URL, payload(nid=nid, date_of_birth="1988-03-12"), format="json"
    )
    for r in (wrong_dob, taken):
        assert r.status_code == 422 and r.json()["code"] == "PROFILE_LINK_FAILED"
        assert nid not in r.content.decode()
    a, b = wrong_dob.json(), taken.json()
    assert (a["code"], a.get("message_bn"), a.get("message_en")) == (
        b["code"],
        b.get("message_bn"),
        b.get("message_en"),
    )
    # an unknown NID is simply created: the refusals above never say *why* they refuse
    assert api(make_citizen()).put(URL, payload(), format="json").status_code == 201


def test_a_malformed_nid_is_reported_without_echoing_it(make_citizen):
    r = api(make_citizen()).put(URL, payload(nid="12ab"), format="json")
    assert r.status_code == 422 and r.json()["code"] == "NID_INVALID_FORMAT"
    assert "12ab" not in r.content.decode()


def test_contact_fields_change_any_time_identity_fields_until_first_submission(make_citizen):
    user = make_citizen()
    api(user).put(URL, payload(), format="json")
    ok = api(user).patch(
        URL, {"mobile": "01811111111", "name_bn": "নতুন নাম", "occupation": "চালক"}, format="json"
    )
    assert (
        ok.status_code == 200
        and ok.json()["name_bn"] == "নতুন নাম"
        and ok.json()["occupation"] == "চালক"
    )
    from django.utils import timezone

    from apps.workflow.models import Application

    Application.objects.create(
        application_no="APP-TEST-1", type="NEW", channel="ONLINE", state="FITNESS_FEE_DUE",
        applicant_person_id=user.person_id, submitted_at=timezone.now(), created_by=user,
    )  # fmt: skip
    assert api(user).get("/api/v1/citizen/me/").json()["identity_locked"] is True
    assert api(user).patch(URL, {"mobile": "01922222222"}, format="json").status_code == 200
    refused = api(user).patch(URL, {"name_bn": "আরেক নাম"}, format="json")
    assert refused.status_code == 422 and refused.json()["code"] == "PROFILE_IDENTITY_LOCKED"
    same = api(user).patch(URL, {"name_bn": "নতুন নাম"}, format="json")
    assert same.status_code == 200  # sending the unchanged value is not a change


def test_contact_update_needs_a_profile(make_citizen):
    r = api(make_citizen()).patch(URL, {"mobile": "01811111111"}, format="json")
    assert r.status_code == 422 and r.json()["code"] == "PROFILE_INCOMPLETE"


def test_profile_link_attempts_are_limited_per_citizen(make_citizen):
    from django.core.cache import cache

    cache.clear()
    user = make_citizen()
    codes = [api(user).put(URL, payload(nid="12ab"), format="json").status_code for _ in range(6)]
    assert codes[:5] == [422] * 5 and codes[5] == 429
    cache.clear()


def test_x21_a_citizen_sees_only_their_own_nid_and_never_another_persons_record(make_citizen):
    """X2.1: no masking is not wider access. A citizen reads their own NID in full; another
    person's record stays closed (rule 19), on the staff person API and in the citizen API."""
    me, other = make_citizen(), make_citizen()
    mine = api(me).put(URL, payload(nid="1987654321098"), format="json")
    assert mine.status_code == 201 and mine.json()["nid"] == "1987654321098"
    theirs = payload(nid="2987654321098", mobile="01812345678")
    assert api(other).put(URL, theirs, format="json").status_code == 201
    other.refresh_from_db()
    got = api(me).get("/api/v1/citizen/me/")
    assert got.status_code == 200 and "2987654321098" not in got.content.decode()
    staff_api = api(me).get(f"/api/v1/person/persons/{other.person_id}/")
    assert staff_api.status_code in (401, 403) and "2987654321098" not in staff_api.content.decode()


def test_a_new_person_gets_the_contacts_the_account_proved(make_citizen):
    """Manual testing: an e-mail sign-up left the person with no contact at all, so the
    handover code could not be sent."""
    user = make_citizen()
    body = payload()
    body.pop("mobile", None)
    body.pop("email", None)
    assert api(user).put(URL, body, format="json").status_code == 201
    user.refresh_from_db()
    person = Person.objects.get(pk=user.person_id)
    assert person.email == user.email
