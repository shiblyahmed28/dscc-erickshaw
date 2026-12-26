# ruff: noqa: F811  (the fixtures are imported from the W4.1 portal tests and used by name)
"""W4.2: DSCC verification, CRO approval, returns, and what Form-1 can find."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.core.models import AuditLog, EventLog
from apps.fleet import chassis_services
from apps.fleet.enums import ChassisApproval
from apps.fleet.models import ChassisMaster
from apps.fleet.tests.test_manufacturer_portal import (  # noqa: F401  (fixtures)
    PORTAL,
    acme,
    admin,
    client,
    do_import,
    images_zip,
    make_maker,
    rider,
    row,
    rows_xlsx,
    user,
)

pytestmark = pytest.mark.django_db

REVIEW = "/api/v1/fleet/chassis-review/"


def staff(django_user_model, role_code, email):
    from apps.iam.models import Role, UserRole

    call_command("seed_permissions", verbosity=0)
    call_command("seed_roles", verbosity=0)
    u = django_user_model.objects.create_user(email, "pw-12345-test", user_type="STAFF")
    UserRole.objects.create(user=u, role=Role.objects.get(code=role_code))
    return u


@pytest.fixture
def verifier(django_user_model, acme):
    return staff(django_user_model, "officer", "verifier@dscc.local")


@pytest.fixture
def cro(django_user_model, acme):
    return staff(django_user_model, "cro", "cro@dscc.local")


@pytest.fixture
def submitted(user, acme, rider):
    """Three chassis of one batch, submitted by the manufacturer."""
    done = do_import(user, rows_xlsx([row(n) for n in (1, 2, 3)]), images_zip((1, 2, 3)))
    bid = done.json()["batch_id"]
    assert (
        client(user).post(PORTAL + "chassis/submit/", {"batch": bid}, format="json").status_code
        == 200
    )
    return bid


def ids(*numbers):
    return [str(ChassisMaster.objects.get(chassis_no=n).pk) for n in numbers]


def status_of(number):
    return ChassisMaster.objects.get(chassis_no=number).approval_status


def reason_of(number):
    """X16 review: staff read why the exact number cannot be picked."""
    [hit] = chassis_services.lookup_for_application(number)
    assert hit["selectable"] is False
    return hit["reason"]


def test_a_submitted_batch_goes_through_verification_and_the_cro_to_the_form1_search(
    user, acme, submitted, verifier, cro
):
    assert reason_of("CH0001") == "CHASSIS_NOT_APPROVED"  # not approved yet
    queue = client(verifier).get(REVIEW + "?stage=verify").json()["results"]
    assert len(queue) == 3
    # a page at a time with the total, or the screen shows "page 1 / " and no way on (X18 B-109)
    one = client(verifier).get(REVIEW + "?stage=verify&page=2&page_size=2").json()
    assert one["count"] == 3 and len(one["results"]) == 1
    batches = client(verifier).get(REVIEW + "batches/?stage=verify").json()["results"]
    assert batches[0]["waiting"] == 3 and batches[0]["manufacturer_code"] == "ACME"
    # the CRO has nothing yet
    assert client(cro).get(REVIEW + "?stage=approve").json()["results"] == []

    ok = client(verifier).post(
        REVIEW + "verify/", {"decision": "VERIFIED", "batch": submitted}, format="json"
    )
    assert ok.status_code == 200 and ok.json()["count"] == 3
    assert status_of("CH0001") == ChassisApproval.VERIFIED
    assert len(client(cro).get(REVIEW + "?stage=approve").json()["results"]) == 3
    assert reason_of("CH0001") == "CHASSIS_NOT_APPROVED"  # still not approved

    done = client(cro).post(
        REVIEW + "decide/", {"approve": True, "batch": submitted}, format="json"
    )
    assert done.status_code == 200 and done.json()["count"] == 3
    found = chassis_services.lookup_for_application("CH0001")
    assert [r["chassis_no"] for r in found] == ["CH0001"] and found[0]["selectable"] is True
    one = ChassisMaster.objects.get(chassis_no="CH0001")
    assert one.verified_by == verifier and one.decided_by == cro and one.decided_at
    # both steps are audited and the manufacturer and the CRO were told
    trail = AuditLog.objects.filter(entity="fleet.chassis", entity_id=one.pk, action="APPROVE")
    assert trail.count() == 2
    assert EventLog.objects.filter(code="chassis.batch_verified").count() == 1
    assert EventLog.objects.filter(code="chassis.batch_reviewed").count() == 1


def test_rows_are_decided_one_by_one_and_a_return_needs_its_reason(
    user, acme, submitted, verifier, cro
):
    c = client(verifier)
    r = c.post(
        REVIEW + "verify/",
        {"decision": "RETURNED", "chassis": ids("CH0002")},
        format="json",
    )
    assert r.status_code in (400, 422) and status_of("CH0002") == ChassisApproval.SUBMITTED
    assert (
        c.post(
            REVIEW + "verify/",
            {"decision": "RETURNED", "chassis": ids("CH0002"), "note": "plate photo blurred"},
            format="json",
        ).status_code
        == 200
    )
    assert (
        c.post(
            REVIEW + "verify/",
            {
                "decision": "REJECTED",
                "chassis": ids("CH0003"),
                "note": "duplicate of a scrapped one",
            },
            format="json",
        ).status_code
        == 200
    )
    assert (
        c.post(
            REVIEW + "verify/", {"decision": "VERIFIED", "chassis": ids("CH0001")}, format="json"
        ).status_code
        == 200
    )
    assert [status_of(n) for n in ("CH0001", "CH0002", "CH0003")] == [
        ChassisApproval.VERIFIED,
        ChassisApproval.RETURNED,
        ChassisApproval.REJECTED,
    ]
    # only the verified row reaches the CRO
    queue = client(cro).get(REVIEW + "?stage=approve").json()["results"]
    assert [q["chassis_no"] for q in queue] == ["CH0001"]
    # a row that is not waiting at the step is refused, and nothing else in the call changes
    again = c.post(
        REVIEW + "verify/",
        {"decision": "VERIFIED", "chassis": ids("CH0002", "CH0001")},
        format="json",
    )
    assert again.status_code in (400, 422)


def test_a_returned_row_is_fixed_by_the_manufacturer_and_submitted_again(
    user, acme, submitted, verifier
):
    client(verifier).post(
        REVIEW + "verify/",
        {"decision": "RETURNED", "chassis": ids("CH0002"), "note": "colour is wrong"},
        format="json",
    )
    cid = ids("CH0002")[0]
    mine = client(user).get(PORTAL + f"chassis/{cid}/").json()
    assert mine["approval_status"] == "RETURNED" and mine["review_note"] == "colour is wrong"
    fixed = client(user).patch(PORTAL + f"chassis/{cid}/", {"colour": "Blue"}, format="json")
    assert fixed.status_code == 200
    again = client(user).post(PORTAL + "chassis/submit/", {"chassis": [cid]}, format="json")
    assert again.status_code == 200
    row_ = ChassisMaster.objects.get(pk=cid)
    assert row_.approval_status == ChassisApproval.SUBMITTED and row_.verified_by is None
    queue = client(verifier).get(REVIEW + "?stage=verify").json()["results"]
    assert "CH0002" in [q["chassis_no"] for q in queue]  # back in the queue with the other two


def test_the_cro_approves_one_and_disapproves_another_and_a_disapproval_is_final(
    user, acme, submitted, verifier, cro
):
    client(verifier).post(
        REVIEW + "verify/", {"decision": "VERIFIED", "batch": submitted}, format="json"
    )
    c = client(cro)
    no_reason = c.post(
        REVIEW + "decide/", {"approve": False, "chassis": ids("CH0003")}, format="json"
    )
    assert no_reason.status_code in (400, 422)
    assert (
        c.post(
            REVIEW + "decide/", {"approve": True, "chassis": ids("CH0001")}, format="json"
        ).status_code
        == 200
    )
    assert (
        c.post(
            REVIEW + "decide/",
            {"approve": False, "chassis": ids("CH0003"), "note": "model not allowed"},
            format="json",
        ).status_code
        == 200
    )
    assert status_of("CH0001") == ChassisApproval.APPROVED
    assert status_of("CH0003") == ChassisApproval.REJECTED
    assert status_of("CH0002") == ChassisApproval.VERIFIED  # left for later
    cid = ids("CH0003")[0]
    assert client(user).patch(
        PORTAL + f"chassis/{cid}/", {"colour": "Red"}, format="json"
    ).status_code in (400, 422)
    assert client(user).post(
        PORTAL + "chassis/submit/", {"chassis": [cid]}, format="json"
    ).status_code in (400, 422)
    assert client(user).get(PORTAL + f"chassis/{cid}/").json()["review_note"] == "model not allowed"


def test_each_step_needs_its_own_permission(user, acme, submitted, verifier, cro):
    body = {"decision": "VERIFIED", "batch": submitted}
    assert client(cro).post(REVIEW + "verify/", body, format="json").status_code == 403
    assert client(cro).get(REVIEW + "?stage=verify").status_code == 403
    assert client(user).post(REVIEW + "verify/", body, format="json").status_code == 403
    assert client(user).get(REVIEW + "batches/").status_code == 403
    client(verifier).post(REVIEW + "verify/", body, format="json")
    dec = {"approve": True, "batch": submitted}
    assert client(verifier).post(REVIEW + "decide/", dec, format="json").status_code == 403
    assert client(verifier).get(REVIEW + "?stage=approve").status_code == 403
    assert client(user).post(REVIEW + "decide/", dec, format="json").status_code == 403


def test_the_form1_search_finds_only_approved_available_chassis_of_a_licensed_maker(
    user, acme, submitted, verifier, cro, admin
):
    client(verifier).post(
        REVIEW + "verify/", {"decision": "VERIFIED", "batch": submitted}, format="json"
    )
    client(cro).post(REVIEW + "decide/", {"approve": True, "batch": submitted}, format="json")
    assert len(chassis_services.lookup_for_application("CH000")) == 3
    # reserved and used chassis are listed but cannot be picked
    one = ChassisMaster.objects.get(chassis_no="CH0001")
    one.status = "BLOCKED"
    one.blocked_reason = "held"
    one.save()
    hit = {r["chassis_no"]: r for r in chassis_services.lookup_for_application("CH000")}
    assert hit["CH0001"]["selectable"] is False and hit["CH0002"]["selectable"] is True
    # an expired licence hides the maker's available chassis
    acme.licence_valid_to = timezone.localdate() - timedelta(days=1)
    acme.save()
    hit = {r["chassis_no"]: r for r in chassis_services.lookup_for_application("CH000")}
    assert "CH0002" not in hit and "CH0003" not in hit
    # staff records are approved at once and findable
    other = make_maker(admin, code="OTHR")
    chassis_services.create_chassis(
        actor=admin,
        manufacturer_id=other.pk,
        chassis_no="ZZ-9999",
        motor_no="ZM-9999",
        seat_capacity=4,
    )
    assert [r["chassis_no"] for r in chassis_services.lookup_for_application("ZZ99")] == ["ZZ9999"]


def test_the_review_roles_are_seeded_and_configurable(django_user_model):
    from apps.iam.registry import DEFAULT_ROLES

    roles = {r.code: r.permissions for r in DEFAULT_ROLES}
    assert {"chassis.verify", "page.chassis_review"} <= set(roles["officer"])
    assert {"chassis.approve", "page.chassis_review"} <= set(roles["cro"])
    assert "chassis.approve" not in roles["officer"]
    assert "chassis.verify" not in roles["cro"]
    assert "chassis.verify" not in roles["manufacturer_user"]


def test_picking_by_id_is_refused_unless_approved_and_licensed_not_only_in_the_search(
    user, acme, submitted, verifier, cro
):
    """The Form-1 step validates a chassis by its id, so the rule must hold there too."""
    from apps.core.exceptions import BusinessRuleError
    from apps.fleet.chassis_services import reserve_chassis, unselectable_reason

    one = ChassisMaster.objects.get(chassis_no="CH0001")
    assert unselectable_reason(one) == "CHASSIS_NOT_APPROVED"  # submitted
    with pytest.raises(BusinessRuleError):
        reserve_chassis(
            actor=verifier, chassis=one, application_id="11111111-1111-1111-1111-111111111111"
        )
    client(verifier).post(
        REVIEW + "verify/", {"decision": "VERIFIED", "batch": submitted}, format="json"
    )
    one.refresh_from_db()
    assert unselectable_reason(one) == "CHASSIS_NOT_APPROVED"  # verified, not yet approved
    client(cro).post(REVIEW + "decide/", {"approve": True, "batch": submitted}, format="json")
    one.refresh_from_db()
    assert unselectable_reason(one) == ""
    acme.licence_valid_to = timezone.localdate() - timedelta(days=1)
    acme.save()
    one = ChassisMaster.objects.select_related("manufacturer").get(pk=one.pk)
    assert unselectable_reason(one) == "CHASSIS_LICENCE_INVALID"
    with pytest.raises(BusinessRuleError):
        reserve_chassis(
            actor=cro, chassis=one, application_id="11111111-1111-1111-1111-111111111111"
        )


def test_each_notification_reaches_the_right_people_with_the_decision(
    user, acme, submitted, verifier, cro
):
    from apps.notify import audiences, catalogue

    ctx = catalogue.build(
        "chassis.batch_submitted", {"manufacturer": acme.pk, "batch": submitted, "count": 3}
    )
    assert ctx is not None
    who = {r.user.pk for r in audiences.resolve("PERMISSION:chassis.verify", ctx) if r.user}
    assert verifier.pk in who and cro.pk not in who and user.pk not in who
    ctx = catalogue.build(
        "chassis.batch_verified", {"manufacturer": acme.pk, "batch": submitted, "count": 3}
    )
    approvers = {r.user.pk for r in audiences.resolve("PERMISSION:chassis.approve", ctx) if r.user}
    assert cro.pk in approvers and verifier.pk not in approvers
    ctx = catalogue.build(
        "chassis.batch_reviewed",
        {
            "manufacturer": acme.pk,
            "batch": submitted,
            "count": 1,
            "decision": "RETURNED",
            "note": "blurry",
        },
    )
    assert ctx.values["decision"]["en"] == "Returned" and ctx.values["note"] == "blurry"
    assert ctx.officer_path == "/officer/manufacturer/chassis"  # the portal's address (B-097)
    mine = {r.user.pk for r in audiences.resolve("EVENT_ORGANISATION", ctx) if r.user}
    assert user.pk in mine and verifier.pk not in mine


def test_two_reviewers_cannot_decide_the_same_rows_twice(user, acme, submitted, verifier, cro):
    body = {"decision": "VERIFIED", "batch": submitted}
    assert client(verifier).post(REVIEW + "verify/", body, format="json").status_code == 200
    again = client(verifier).post(REVIEW + "verify/", body, format="json")
    assert again.status_code in (400, 422)  # nothing is waiting any more
    named = {"decision": "REJECTED", "chassis": ids("CH0001"), "note": "late"}
    assert client(verifier).post(REVIEW + "verify/", named, format="json").status_code in (400, 422)
    assert status_of("CH0001") == ChassisApproval.VERIFIED
