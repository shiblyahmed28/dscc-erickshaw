import pytest
from django.db import IntegrityError, transaction
from rest_framework.test import APIClient

from apps.core.exceptions import BusinessRuleError
from apps.fleet import services as fleet_services
from apps.person import selectors
from apps.person import services as person_services
from apps.person.models import Person
from apps.person.tests.factories import fake_nid, make_person
from apps.workflow import gates, services
from apps.workflow.models import Application
from apps.workflow.tests.factories import World, person_input

pytestmark = pytest.mark.django_db


@pytest.fixture
def staff(django_user_model, grant):
    n = {"i": 0}

    def make(*codes):
        n["i"] += 1
        u = django_user_model.objects.create_user(
            f"n{n['i']}@dscc.local", "pw-12345-test", user_type="STAFF"
        )
        if codes:
            grant(u, *codes)
        return u

    return make


def api(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


def no_nid(**over):
    base = person_input(**over)
    base.pop("nid", None)
    return base


# ------------------------------------------------------------------ persons


def test_a_person_can_be_added_without_a_nid_and_several_can_share_the_empty_value(staff):
    actor = staff()
    a = make_person(actor, nid=None, name_en="NO NID ONE")
    b = make_person(actor, nid=None, name_en="NO NID TWO")
    assert a.has_nid is False and (a.nid_hash, a.nid_encrypted, a.nid_last4) == (None, None, "")
    assert a.pk != b.pk  # two people without a NID do not collide on the unique hash
    with transaction.atomic(), pytest.raises(IntegrityError):  # the hash is still unique when set
        Person.objects.create(**{**_row(), "nid_hash": "h" * 64, "nid_last4": "1234"})
        Person.objects.create(**{**_row(), "nid_hash": "h" * 64, "nid_last4": "1234"})
    with pytest.raises(ValueError):  # half a NID is never stored
        Person(**_row(), nid_last4="1234").save()


def _row():
    from datetime import date

    return {"name_bn": "ক", "date_of_birth": date(1990, 1, 1), "gender": "MALE"}


def test_the_api_creates_and_shows_a_person_without_a_nid(staff):
    u = staff("person.create", "page.owners", "page.drivers")
    r = api(u).post(
        "/api/v1/person/persons/",
        {"name_bn": "সুমন", "date_of_birth": "1990-01-01", "gender": "MALE", "as_driver": True},
        format="json",
    )
    assert r.status_code == 201, r.content
    body = r.json()
    assert body["has_nid"] is False and body["nid_masked"] == "" and body["driver_no"]
    with_nid = api(u).post(
        "/api/v1/person/persons/",
        {"nid": fake_nid(), "name_bn": "সুমন ২", "date_of_birth": "1990-01-01", "gender": "MALE"},
        format="json",
    )
    assert with_nid.json()["has_nid"] is True and with_nid.json()["nid_masked"].startswith("••")
    blank = api(u).post(
        "/api/v1/person/persons/",
        {"nid": "", "name_bn": "ফাঁকা", "date_of_birth": "1990-01-01", "gender": "MALE"},
        format="json",
    )
    assert blank.status_code == 201 and blank.json()["has_nid"] is False
    bad = api(u).post(
        "/api/v1/person/persons/",
        {"nid": "12ab", "name_bn": "ভুল", "date_of_birth": "1990-01-01", "gender": "MALE"},
        format="json",
    )
    assert (
        bad.status_code == 422 and bad.json()["code"] == "NID_INVALID_FORMAT"
    )  # given, so checked


def test_a_nid_can_be_added_later_without_a_reason_but_changing_one_needs_it(staff):
    actor = staff()
    p = make_person(actor, nid=None)
    nid = fake_nid()
    done = person_services.update_person(actor=actor, person=p, nid=nid)
    assert done.has_nid and done.nid_last4 == nid[-4:] and done.nid_verify_status == "UNVERIFIED"
    with pytest.raises(BusinessRuleError) as e:
        person_services.update_person(actor=actor, person=done, nid=fake_nid())
    assert e.value.code == "NID_CHANGE_REASON_REQUIRED"
    other = make_person(actor, nid=None)
    with pytest.raises(BusinessRuleError) as e:
        person_services.update_person(actor=actor, person=other, nid=nid)  # already someone else's
    assert e.value.code == "PERSON_EXISTS"


def test_reveal_and_verify_say_there_is_no_nid(staff):
    actor = staff()
    p = make_person(actor, nid=None)
    with pytest.raises(BusinessRuleError) as e:
        person_services.reveal_nid(actor=actor, person=p, reason="needed for the file")
    assert e.value.code == "NID_NOT_SET"
    from django.test import override_settings

    with override_settings(NID_VERIFY_MODE="manual"), pytest.raises(BusinessRuleError) as e2:
        person_services.verify_nid(actor=actor, person=p)
    assert e2.value.code in ("NID_NOT_SET", "NID_VERIFY_DISABLED")


def test_similar_people_are_offered_as_a_hint_and_never_block(staff):
    actor = staff()
    twin = make_person(actor, name_bn="করিম", mobile="01911111111")
    rows = selectors.similar_persons(name_bn="করিম", date_of_birth=twin.date_of_birth)
    assert [p.pk for p in rows] == [twin.pk]
    assert [p.pk for p in selectors.similar_persons(mobile="01911111111")] == [twin.pk]
    assert list(selectors.similar_persons(name_bn="অন্য", date_of_birth=twin.date_of_birth)) == []
    assert list(selectors.similar_persons()) == []
    u = staff("person.create", "page.owners")
    r = api(u).post(
        "/api/v1/person/persons/similar/",
        {"name_bn": "করিম", "date_of_birth": str(twin.date_of_birth)},
        format="json",
    )
    assert r.status_code == 200 and [x["id"] for x in r.json()] == [str(twin.pk)]
    assert "nid" not in r.json()[0]  # masked only: there is never a plain NID field
    assert (
        api(staff()).post("/api/v1/person/persons/similar/", {}, format="json").status_code == 403
    )


# ------------------------------------------------------------------ workflow


@pytest.fixture
def world(staff):
    return World(staff())


def test_the_counter_wizard_accepts_an_owner_and_drivers_without_a_nid_and_flags_it(world):
    app = world.draft()
    owner = {"mode": "new", "person": no_nid()}
    app, r = services.save_step(actor=world.actor, application=app, step="owner", data=owner)
    assert r.valid and [w["flag"] for w in r.warnings] == ["NID_MISSING"]
    assert r.data["summary"]["nid_masked"] == ""
    drivers = {
        "drivers": [{"shift": "DAY", "who": "new", "person": no_nid(date_of_birth="1991-01-01")}]
    }
    _, d = services.save_step(actor=world.actor, application=app, step="drivers", data=drivers)
    assert d.valid and [w["flag"] for w in d.warnings] == ["NID_MISSING"]
    assert "NID_MISSING" in services.steps.flags_of(services.validate_all(app))


def test_submit_creates_the_people_without_a_nid_and_the_limit_is_not_checked(world):
    app = world.fill(
        world.draft(),
        owner={"mode": "new", "person": no_nid()},
        drivers={"drivers": [{"shift": "DAY", "who": "owner"}]},
    )
    done = services.submit_application(actor=world.actor, application=app)
    owner = done.applicant_person
    assert owner.has_nid is False and owner.nid_hash is None
    assert "NID_MISSING" in done.flags and "OVER_NID_LIMIT" not in done.flags
    assert owner.owner_profile.owner_no
    assert fleet_services  # the vehicle was created for that owner
    assert done.vehicle.ownerships.get().person_id == owner.pk


def test_an_existing_person_without_a_nid_is_flagged_not_counted(world, staff):
    p = make_person(world.actor, nid=None)
    app = world.draft()
    _, r = services.save_step(
        actor=world.actor,
        application=app,
        step="owner",
        data={"mode": "existing", "person_id": str(p.pk)},
    )
    assert r.valid and [w["flag"] for w in r.warnings] == ["NID_MISSING"]
    assert "nid_count" not in r.data


def test_the_nid_present_gate_is_available_and_off_by_default(world):
    app = world.fill(world.draft(), owner={"mode": "new", "person": no_nid()})
    done = services.submit_application(actor=world.actor, application=app)
    assert "NID_PRESENT" in gates.known()
    assert [g.name for g in gates.failed(done, ["NID_PRESENT"])] == ["NID_PRESENT"]
    person_services.update_person(actor=world.actor, person=done.applicant_person, nid=fake_nid())
    done = Application.objects.get(pk=done.pk)
    assert gates.failed(done, ["NID_PRESENT"]) == []
    from apps.workflow import engine

    ok = engine.validate_policy_steps(
        [
            {
                "step_no": 1,
                "role": "approver",
                "mode": "ANY_ONE",
                "sla_working_days": 3,
                "gates": ["NID_PRESENT"],
            }
        ]
    )
    assert "POLICY_GATE_UNKNOWN" not in [i["code"] for i in ok]


def test_the_owner_profile_has_no_limit_meter_without_a_nid(world, staff):
    from apps.fleet import profiles

    p = make_person(world.actor, nid=None, as_owner=True)
    from datetime import date

    assert profiles.nid_meter(p, date.today()) is None
    q = make_person(world.actor, as_owner=True)
    assert profiles.nid_meter(q, date.today())["level"] == "OK"
