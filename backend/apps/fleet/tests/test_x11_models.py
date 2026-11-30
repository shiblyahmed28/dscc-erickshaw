# ruff: noqa: F811  (fixtures are imported and used by name)
"""X1.1 S3: a manufacturer's own model starts PENDING, needs a valid licence, and only DSCC
(``model.review``) approves or rejects it."""

from datetime import timedelta

import pytest
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog
from apps.fleet import model_review, submissions
from apps.fleet.models import ApprovedModel

from .test_manufacturer_portal import PORTAL, acme, admin, client, maker_user, user  # noqa: F401

pytestmark = pytest.mark.django_db
REVIEW = "/api/v1/fleet/model-review/"


@pytest.fixture
def reviewer(django_user_model, grant):
    u = django_user_model.objects.create_user("rev@dscc.local", "pw-12345-test", user_type="STAFF")
    grant(u, "model.review", "page.chassis_review")
    return u


def test_a_portal_model_starts_pending(user):
    r = client(user).post(PORTAL + "models/", {"model_name": "Zip", "seats": 4}, format="json")
    assert r.status_code == 201, r.content
    assert r.json()["status"] == "PENDING"
    assert ApprovedModel.objects.get(model_name="Zip").status == "PENDING"


def test_an_expired_licence_cannot_add_a_model(user, acme):
    acme.licence_valid_to = timezone.localdate() - timedelta(days=1)
    acme.save()
    with pytest.raises(BusinessRuleError) as e:
        submissions.add_model(actor=user, maker=acme, model_name="Late", seats=4)
    assert e.value.code == "MANUFACTURER_LICENCE_INVALID"


def test_dscc_approves_or_rejects_and_it_is_audited(user, acme, reviewer):
    zip_ = submissions.add_model(actor=user, maker=acme, model_name="Zip", seats=4)
    other = submissions.add_model(actor=user, maker=acme, model_name="Bad", seats=2)
    listed = client(reviewer).get(REVIEW)
    assert listed.status_code == 200
    assert {m["model_name"] for m in listed.json()["results"]} == {"Zip", "Bad"}
    ok = client(reviewer).post(f"{REVIEW}{zip_.pk}/decide/", {"approve": True}, format="json")
    assert ok.status_code == 200 and ok.json()["status"] == "APPROVED"
    no_reason = client(reviewer).post(
        f"{REVIEW}{other.pk}/decide/", {"approve": False}, format="json"
    )
    assert no_reason.status_code in (400, 422)
    no = client(reviewer).post(
        f"{REVIEW}{other.pk}/decide/", {"approve": False, "note": "No BUET test"}, format="json"
    )
    assert no.json()["status"] == "REJECTED"
    zip_.refresh_from_db()
    assert zip_.approved_on == timezone.localdate()
    assert (
        AuditLog.objects.filter(entity="fleet.approved_model", entity_id=str(zip_.pk)).count() >= 2
    )
    with pytest.raises(BusinessRuleError):  # decided once
        model_review.decide(actor=reviewer, model=zip_, approve=False, note="again")


def test_the_manufacturer_cannot_approve_its_own_model(user, acme):
    zip_ = submissions.add_model(actor=user, maker=acme, model_name="Zip", seats=4)
    r = client(user).post(f"{REVIEW}{zip_.pk}/decide/", {"approve": True}, format="json")
    assert r.status_code == 403
    zip_.refresh_from_db()
    assert zip_.status == "PENDING"


def test_a_pending_model_cannot_be_used_for_chassis_or_offered(user, acme, django_user_model):
    submissions.add_model(actor=user, maker=acme, model_name="Zip", seats=4)
    with pytest.raises(BusinessRuleError):
        submissions.add_chassis(
            actor=user, maker=acme, chassis_no="CH-0700", motor_no="MT-0700", model="Zip"
        )
    citizen = django_user_model.objects.create_user("cz@example.com", None, user_type="CITIZEN")
    names = [m["model_name"] for m in client(citizen).get("/api/v1/citizen/models/").json()]
    assert "Zip" not in names


def test_a_seat_count_taken_away_blocks_the_approval(admin, user, acme, reviewer):
    from apps.fleet import manufacturers

    mini = submissions.add_model(actor=user, maker=acme, model_name="Mini", seats=2)
    manufacturers.set_capacities(actor=admin, manufacturer=acme, seats=[4])
    with pytest.raises(BusinessRuleError) as e:
        model_review.decide(actor=reviewer, model=mini, approve=True)
    assert e.value.code == "SEATS_NOT_ALLOWED"
