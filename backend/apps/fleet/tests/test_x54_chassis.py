# ruff: noqa: F811  (fixtures are imported and used by name)
"""X5.4: chassis within the model quota, with all its part numbers; the sale record and its code;
the freeze after wrong checks."""

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from types import SimpleNamespace

import pytest
import time_machine
from django.db import connections
from django.utils import timezone

from apps.core import pdf, pii
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, EventLog
from apps.fleet import (
    chassis_approval,
    chassis_services,
    protection,
    quota,
    sales,
    services,
    submissions,
)
from apps.fleet.enums import ChassisApproval
from apps.fleet.models import ChassisClaimAttempt, ChassisMaster, ChassisSale
from apps.licensing import services as licensing
from apps.licensing.enums import LicenceStatus
from apps.licensing.models import Licence
from apps.person.tests.factories import fake_nid

from .chassis_helpers import add, components, licence_model
from .test_manufacturer_portal import (  # noqa: F401  (fixtures and helpers)
    PORTAL,
    acme,
    admin,
    client,
    do_import,
    images_zip,
    maker_user,
    row,
    rows_xlsx,
    user,
)

pytestmark = pytest.mark.django_db


def code_of(call) -> str:
    with pytest.raises(BusinessRuleError) as e:
        call()
    return e.value.code


def model_with_quota(admin, maker, quota, name="Rider"):
    model = services.create_model(
        actor=admin, manufacturer_id=maker.pk, passenger_capacity=4, model_name=name
    )
    return model, licence_model(admin, maker, model, quota=quota)


@pytest.fixture
def three(admin, acme):
    """The model "Rider" with a quota of three."""
    return model_with_quota(admin, acme, 3)[1]


def used(licence) -> tuple[int, str]:
    licence.refresh_from_db()
    return licence.quota_used, licence.status


# ------------------------------------------------------------------ quota


def test_each_chassis_takes_a_place_and_the_full_quota_refuses(user, acme, three):
    first = add(user, acme, "1")
    assert first.quota_licence_id == three.pk and used(three) == (1, "ACTIVE")
    add(user, acme, "2")
    add(user, acme, "3")
    assert used(three) == (3, "CLOSED")
    assert code_of(lambda: add(user, acme, "4")) == "CHASSIS_QUOTA_FULL"
    assert ChassisMaster.objects.count() == 3


def test_a_deleted_draft_gives_its_place_back_and_reopens_a_full_licence(user, acme, admin):
    _, licence = model_with_quota(admin, acme, 1)
    draft = add(user, acme, "1")
    assert used(licence) == (1, "CLOSED")
    submissions.delete_draft(actor=user, chassis=draft)
    assert used(licence) == (0, "ACTIVE")
    add(user, acme, "2")


def test_changing_the_model_of_a_draft_moves_the_place(user, acme, admin, three):
    _, other = model_with_quota(admin, acme, 5, name="Cargo")
    draft = add(user, acme, "1")
    submissions.update_chassis(actor=user, maker=acme, chassis=draft, model="Cargo")
    draft.refresh_from_db()
    assert draft.quota_licence_id == other.pk
    assert used(three) == (0, "ACTIVE") and used(other) == (1, "ACTIVE")
    submissions.update_chassis(actor=user, maker=acme, chassis=draft, colour="Red", model="cargo")
    assert used(other) == (1, "ACTIVE")  # the same model takes nothing again


def test_staff_cannot_move_a_chassis_that_counts_against_a_quota(user, acme, admin, three):
    draft = add(user, acme, "1")
    assert (
        code_of(lambda: chassis_services.update_chassis(actor=admin, chassis=draft, model="X"))
        == "CHASSIS_QUOTA_MODEL_FIXED"
    )


def test_a_rejected_chassis_frees_its_place_and_a_returned_one_keeps_it(user, acme, admin, three):
    a, b = add(user, acme, "1"), add(user, acme, "2")
    ChassisMaster.objects.filter(pk__in=[a.pk, b.pk]).update(
        approval_status=ChassisApproval.SUBMITTED
    )
    chassis_approval.verify(
        actor=admin, decision=ChassisApproval.RETURNED, chassis_ids=[a.pk], note="redo"
    )
    assert used(three) == (2, "ACTIVE")
    chassis_approval.verify(
        actor=admin, decision=ChassisApproval.REJECTED, chassis_ids=[b.pk], note="no"
    )
    assert used(three) == (1, "ACTIVE")


def test_a_model_without_a_valid_model_licence_gets_no_chassis(user, acme, admin, three):
    services.create_model(
        actor=admin, manufacturer_id=acme.pk, passenger_capacity=4, model_name="Bare"
    )
    assert code_of(lambda: add(user, acme, "1", model="Bare")) == "CHASSIS_NO_MODEL_LICENCE"
    licensing.suspend(actor=admin, licence=three, reason="inspection")
    assert code_of(lambda: add(user, acme, "2")) == "CHASSIS_NO_MODEL_LICENCE"
    assert ChassisMaster.objects.count() == 0


def test_a_draft_cannot_be_submitted_once_its_model_licence_is_suspended(user, acme, admin, three):
    draft = add(user, acme, "1")
    for view in ("FRONT", "BACK", "LEFT", "RIGHT"):
        submissions.set_photo(
            actor=user, chassis=draft, view=view, file_id=components(user, "x")["plate_photo"]
        )
    ChassisMaster.objects.filter(pk=draft.pk).update(
        manufacture_year=2026, colour="Green", body_type="Open", length_mm=2400,
        width_mm=1200, height_mm=1700, speed_limiter_kmh=20, horn_db=35,
        speedometer_fitted=True,
    )  # fmt: skip
    draft.battery.__class__.objects.filter(chassis=draft).update(
        capacity_ah=100, voltage_v=48, brand="B", weight_kg=24
    )
    licensing.suspend(actor=admin, licence=three, reason="inspection")
    assert (
        code_of(lambda: submissions.submit(actor=user, maker=acme, chassis_ids=[draft.pk]))
        == "CHASSIS_NO_MODEL_LICENCE"
    )


@pytest.mark.django_db(transaction=True)
def test_two_entries_at_once_cannot_both_take_the_last_place(user, acme, admin):
    _, licence = model_with_quota(admin, acme, 1)
    files = {n: components(user, n) for n in ("1", "2")}

    def worker(n):
        try:
            submissions.add_chassis(maker=acme, chassis_no=f"CH-{n}", **files[n])
            return "ok"
        except BusinessRuleError as refused:
            return refused.code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = sorted(pool.map(worker, ["1", "2"]))
    assert results[1] == "ok" and results[0] == "CHASSIS_QUOTA_FULL"
    assert used(licence) == (1, "CLOSED") and ChassisMaster.objects.count() == 1


def test_an_import_over_the_quota_creates_nothing(user, acme, admin, three):
    content, pictures = rows_xlsx([row(n) for n in range(1, 6)]), images_zip(range(1, 6))
    check = do_import(user, content, pictures, dry_run=True).json()
    assert [e["row"] for e in check["errors"]] == [5, 6]
    assert "over the quota" in check["errors"][0]["problems"][0]
    assert do_import(user, content, pictures).status_code in (400, 422)
    assert ChassisMaster.objects.count() == 0 and used(three) == (0, "ACTIVE")
    ok = do_import(user, rows_xlsx([row(1), row(2), row(3)]), images_zip([1, 2, 3]))
    assert ok.status_code == 200 and used(three) == (3, "CLOSED")


# ------------------------------------------------------------------ the part numbers


@pytest.mark.parametrize(
    ("blank", "missing"),
    [
        ({"controller_no": " "}, "controller_no"),
        ({"speedometer_no": ""}, "speedometer_no"),
        ({"battery": {}}, "battery_serial"),
        ({"plate_photo": None}, "plate_photo"),
    ],
)
def test_a_chassis_needs_every_part_number_and_the_plate_photo(user, acme, three, blank, missing):
    with pytest.raises(BusinessRuleError) as e:
        add(user, acme, "1", **blank)
    assert e.value.code == "CHASSIS_COMPONENTS_REQUIRED"
    assert e.value.data == {"missing": [missing]}
    assert ChassisMaster.objects.count() == 0 and used(three) == (0, "ACTIVE")


def test_a_part_number_can_be_corrected_but_not_removed(user, acme, three):
    draft = add(user, acme, "1")
    assert (
        code_of(
            lambda: submissions.update_chassis(
                actor=user, maker=acme, chassis=draft, speedometer_no=""
            )
        )
        == "CHASSIS_COMPONENTS_REQUIRED"
    )
    done = submissions.update_chassis(
        actor=user, maker=acme, chassis=draft, speedometer_no="SP-NEW"
    )
    assert done.speedometer_no == "SP-NEW"


def test_an_import_needs_the_part_columns_and_a_plate_picture(user, acme, three):
    content = rows_xlsx([row(1, speedometer_serial=""), row(2)])
    report = do_import(user, content, images_zip([1]), dry_run=True).json()
    problems = {e["row"]: " ".join(e["problems"]) for e in report["errors"]}
    assert "speedometer_serial: required" in problems[2]
    assert "chassis plate photo: required" in problems[3]
    assert report["create"] == 0  # a refused row is not counted as importable (X18 B-108)


# ------------------------------------------------------------------ the sale


@pytest.fixture
def printed(monkeypatch):
    """What each invoice PDF was made from."""
    seen: list[dict] = []

    def render(template, context):
        seen.append(context)
        return b"%PDF-1.7 test"

    monkeypatch.setattr(pdf, "render_bytes", render)
    return seen


@pytest.fixture
def approved(user, acme, three):
    chassis = add(user, acme, "1")
    ChassisMaster.objects.filter(pk=chassis.pk).update(approval_status=ChassisApproval.APPROVED)
    chassis.refresh_from_db()
    return chassis


def sell(user, acme, chassis, **over):
    values = {
        "method": "CODE",
        "dealer_name": "Mirpur Dealer",
        "sold_on": timezone.localdate(),
        "invoice_no": "INV-1",
        **over,
    }
    return sales.record_sale(actor=user, maker=acme, chassis=chassis, **values)


def claim(chassis_no="CH-1", code="", nid_hash=None):
    return chassis_services.claim(chassis_no=chassis_no, sale_code=code, citizen_nid_hash=nid_hash)


def everything_stored() -> str:
    rows = [
        *AuditLog.objects.values("before", "after"),
        *EventLog.objects.values("payload"),
        *ChassisSale.objects.values(),
        *ChassisMaster.objects.values(),
    ]
    return str(rows)


def test_the_sale_code_is_given_once_and_only_its_hash_is_kept(user, acme, approved, printed):
    sale, code, document = sell(user, acme, approved)
    assert document.startswith(b"%PDF") and printed[-1]["sale_code"] == code
    assert len(code.replace("-", "")) == 10
    plain = code.replace("-", "")
    stored = everything_stored()
    assert code not in stored and plain not in stored
    approved.refresh_from_db()
    assert approved.claim_code_hash == pii.code_hash(code)
    assert claim(code=code.lower()).pk == approved.pk
    sales.reprint(maker=acme, chassis=approved)
    assert printed[-1]["sale_code"] == "" and sale.code_count == 1


def test_a_new_code_stops_the_old_one(user, acme, approved, printed):
    _, old, _ = sell(user, acme, approved)
    sale, new, _ = sales.regenerate_code(actor=user, maker=acme, chassis=approved)
    assert new != old and sale.code_count == 2
    assert claim(code=old) is None and claim(code=new).pk == approved.pk


def test_a_sale_by_nid_keeps_the_nid_sealed_and_has_no_code(user, acme, approved, printed):
    nid = fake_nid()
    sale, code, _ = sell(user, acme, approved, method="NID", buyer_nid=nid)
    assert code == "" and printed[-1]["buyer_nid"] == nid
    assert pii.plain_nid(sale) == nid and nid not in everything_stored()
    assert claim(nid_hash=pii.nid_hash(nid)).pk == approved.pk
    assert (
        code_of(lambda: sales.regenerate_code(actor=user, maker=acme, chassis=approved))
        == "CHASSIS_SALE_NO_CODE"
    )


def test_a_later_sale_closes_the_earlier_one_and_history_stays(user, acme, approved, printed):
    _, old, _ = sell(user, acme, approved)
    _, new, _ = sell(user, acme, approved, invoice_no="INV-2")
    assert list(approved.sales.values_list("invoice_no", "is_current").order_by("invoice_no")) == [
        ("INV-1", False),
        ("INV-2", True),
    ]
    assert claim(code=old) is None and claim(code=new).pk == approved.pk
    assert (
        code_of(lambda: chassis_services.delete_chassis(actor=user, chassis=approved))
        == "CHASSIS_DELETE_BLOCKED"
    )


def test_a_sale_needs_an_approved_free_chassis_and_its_details(user, acme, approved, printed):
    tomorrow = timezone.localdate() + timedelta(days=1)
    for bad in ({"dealer_name": " "}, {"invoice_no": ""}, {"sold_on": tomorrow}):
        assert code_of(lambda bad=bad: sell(user, acme, approved, **bad)) == "CHASSIS_SALE_FIELDS"
    ChassisMaster.objects.filter(pk=approved.pk).update(approval_status="SUBMITTED")
    assert code_of(lambda: sell(user, acme, approved)) == "CHASSIS_SALE_NOT_ALLOWED"


def test_the_portal_sale_answers_with_the_code_and_pdf_uncached(user, acme, approved, printed):
    api = client(user)
    url = PORTAL + f"chassis/{approved.pk}/"
    done = api.post(
        url + "sale/",
        {
            "method": "CODE",
            "dealer_name": "Dealer",
            "sold_on": str(timezone.localdate()),
            "invoice_no": "INV-9",
        },
        format="json",
    )
    assert done.status_code == 200, done.json()
    body = done.json()
    assert body["sale_code"] and body["invoice_pdf"] and done["Cache-Control"] == "no-store"
    assert body["chassis"]["sales"][0]["invoice_no"] == "INV-9"
    assert body["sale_code"] not in str(api.get(url).json())
    again = api.get(url + "sale-invoice/")
    assert again.status_code == 200 and again["Content-Type"] == "application/pdf"
    assert printed[-1]["sale_code"] == ""


def test_another_maker_cannot_sell_or_read_the_invoice(
    user, acme, approved, printed, admin, django_user_model, grant
):
    from .test_manufacturer_portal import make_maker

    other = make_maker(admin, "OMEGA")
    theirs = client(maker_user(django_user_model, grant, other))
    url = PORTAL + f"chassis/{approved.pk}/"
    assert theirs.post(url + "sale/", {}, format="json").status_code == 404
    assert theirs.get(url + "sale-invoice/").status_code == 404
    assert theirs.post(url + "sale-code/").status_code == 404


# ------------------------------------------------------------------ the freeze


@pytest.fixture
def sold(user, acme, approved, printed):
    _, code, _ = sell(user, acme, approved)
    return SimpleNamespace(chassis=approved, code=code)


def frozen(chassis) -> bool:
    chassis.refresh_from_db()
    return chassis.frozen_at is not None


def test_five_wrong_codes_freeze_the_chassis_and_alert(sold, django_user_model, grant):
    from django.core.management import call_command

    from apps.notify import services as notify
    from apps.notify.models import Message

    call_command("seed_templates", verbosity=0)

    def officer(name, *codes):
        who = django_user_model.objects.create_user(name, "pw-12345-test", user_type="STAFF")
        grant(who, *codes)
        return who

    dscc = officer("dscc.chassis@dscc.local", "chassis.unfreeze")
    police = officer("police.view@dscc.local", "page.police_dashboard")
    other = officer("other@dscc.local", "chassis.view")
    for _ in range(4):
        assert claim(code="WRONG-CODE") is None
    assert not frozen(sold.chassis)
    assert claim(code="WRONG-CODE") is None
    # the subscriber is off in tests: hand the logged event to the notification service
    notify.handle_event(EventLog.objects.get(code="chassis.suspicious_attempt").pk)
    told = set(
        Message.objects.filter(event_code="chassis.suspicious_attempt").values_list(
            "recipient_user", flat=True
        )
    )
    assert {dscc.pk, police.pk} <= told and other.pk not in told
    assert frozen(sold.chassis) and sold.chassis.freeze_reason == "FAILED_ATTEMPTS"
    events = EventLog.objects.filter(code="chassis.suspicious_attempt")
    assert [e.payload["chassis"] for e in events] == [str(sold.chassis.pk)]
    # the right code now gets the same nothing
    assert claim(code=sold.code) is None
    claim(code="WRONG-CODE")
    assert EventLog.objects.filter(code="chassis.suspicious_attempt").count() == 1


def test_only_failures_inside_the_window_count(sold):
    with time_machine.travel(timezone.now() - timedelta(hours=25), tick=False):
        for _ in range(4):
            claim(code="WRONG-CODE")
    claim(code="WRONG-CODE")
    assert not frozen(sold.chassis)


def test_the_limit_and_the_window_come_from_the_settings(sold):
    from apps.compliance.tests.helpers import police_setting

    police_setting("CHASSIS_FAILED_ATTEMPTS_FREEZE", 2)
    claim(code="WRONG-CODE")
    claim(code="WRONG-CODE")
    assert frozen(sold.chassis)


def test_unknown_numbers_are_recorded_but_freeze_nothing(sold):
    for _ in range(8):
        claim(chassis_no="NOPE-1", code="x")
    assert ChassisClaimAttempt.objects.filter(chassis=None, counted=False).count() == 8
    assert not frozen(sold.chassis)


def test_wrong_codes_never_freeze_a_draft(sold):
    ChassisMaster.objects.filter(pk=sold.chassis.pk).update(approval_status="DRAFT")
    for _ in range(6):
        claim(code="WRONG-CODE")
    assert not frozen(sold.chassis)


def test_an_officer_unfreezes_with_a_reason_and_the_count_starts_again(sold, admin):
    for _ in range(5):
        claim(code="WRONG-CODE")
    assert (
        code_of(lambda: protection.unfreeze(actor=admin, chassis=sold.chassis, reason=" "))
        == "CHASSIS_UNFREEZE_REASON_REQUIRED"
    )
    protection.unfreeze(actor=admin, chassis=sold.chassis, reason="the buyer mistyped")
    assert not frozen(sold.chassis) and claim(code=sold.code).pk == sold.chassis.pk
    claim(code="WRONG-CODE")  # the five before the unfreeze are not counted again
    assert not frozen(sold.chassis)
    entry = AuditLog.objects.filter(
        entity="fleet.chassis", entity_id=str(sold.chassis.pk), after__frozen=False
    ).get()
    assert entry.after["unfreeze_reason"] == "the buyer mistyped"


def test_a_frozen_chassis_cannot_be_sold_picked_reserved_or_deleted(sold, user, acme, admin):
    protection.freeze(chassis_id=sold.chassis.pk, reason="DUPLICATE_SERIAL")
    sold.chassis.refresh_from_db()
    assert chassis_services.unselectable_reason(sold.chassis) == "CHASSIS_FROZEN"
    assert code_of(lambda: sell(user, acme, sold.chassis)) == "CHASSIS_FROZEN"
    assert (
        code_of(
            lambda: chassis_services.reserve_chassis(
                actor=admin,
                chassis=sold.chassis,
                application_id="11111111-1111-1111-1111-111111111111",
            )
        )
        == "CHASSIS_NOT_AVAILABLE"
    )
    seen = chassis_services.officer_status(sold.chassis)
    assert seen["frozen"] is True


def test_unfreezing_needs_its_permission_and_is_never_the_makers(
    sold, user, django_user_model, grant
):
    for _ in range(5):
        claim(code="WRONG-CODE")
    url = f"/api/v1/fleet/chassis/{sold.chassis.pk}/unfreeze/"
    viewer = django_user_model.objects.create_user(
        "viewer@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(viewer, "chassis.view", "chassis.manage")
    assert client(viewer).post(url, {"reason": "x"}, format="json").status_code == 403
    assert client(user).post(url, {"reason": "x"}, format="json").status_code == 403
    officer = django_user_model.objects.create_user(
        "officer@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    grant(officer, "chassis.view", "chassis.unfreeze")
    done = client(officer).post(url, {"reason": "checked"}, format="json")
    assert done.status_code == 200 and done.json()["frozen"] is False
    listed = client(officer).get("/api/v1/fleet/chassis/?status=FROZEN").json()
    assert listed["count"] == 0


def test_a_registered_chassis_is_never_free_again(sold, admin):
    from .factories import make_row_vehicle

    ChassisMaster.objects.filter(pk=sold.chassis.pk).update(
        status="USED", used_by_vehicle=make_row_vehicle()
    )
    sold.chassis.refresh_from_db()
    assert claim(code=sold.code) is None
    for call in (
        lambda: chassis_services.release_chassis(actor=admin, chassis=sold.chassis),
        lambda: chassis_services.block_chassis(actor=admin, chassis=sold.chassis, reason="x"),
    ):
        assert code_of(call) == "CHASSIS_BAD_TRANSITION"
    assert (
        code_of(lambda: chassis_services.delete_chassis(actor=admin, chassis=sold.chassis))
        == "CHASSIS_DELETE_BLOCKED"
    )
    assert Licence.objects.filter(status=LicenceStatus.ACTIVE).exists()


@pytest.mark.django_db(transaction=True)
def test_two_takes_of_the_last_place_at_the_same_moment(user, acme, admin):
    """Races the licence lock itself (the entry test above may queue on the batch number first)."""
    model, licence = model_with_quota(admin, acme, 1)
    start = threading.Barrier(2)

    def worker(_):
        try:
            start.wait(timeout=10)
            quota.take(actor=user, maker=acme, model=model)
            return "ok"
        except BusinessRuleError as refused:
            return refused.code
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = sorted(pool.map(worker, range(2)))
    assert results == ["CHASSIS_QUOTA_FULL", "ok"]
    assert used(licence) == (1, "CLOSED")


def test_a_reserved_chassis_is_not_frozen_by_a_stranger(sold, admin):
    chassis_services.reserve_chassis(
        actor=admin,
        chassis=sold.chassis,
        application_id="11111111-1111-1111-1111-111111111111",
    )
    for _ in range(6):
        claim(code="WRONG-CODE")
    assert not frozen(sold.chassis)


def test_a_chassis_frozen_after_it_was_reserved_cannot_be_registered(sold, admin):
    from .factories import make_row_vehicle

    application = "11111111-1111-1111-1111-111111111111"
    chassis_services.reserve_chassis(actor=admin, chassis=sold.chassis, application_id=application)
    protection.freeze(chassis_id=sold.chassis.pk, reason="DUPLICATE_SERIAL")
    assert (
        code_of(
            lambda: chassis_services.mark_chassis_used(
                actor=admin,
                chassis=sold.chassis,
                vehicle=make_row_vehicle(),
                application_id=application,
            )
        )
        == "CHASSIS_FROZEN"
    )


def test_every_refused_check_costs_the_same_queries(sold, django_assert_num_queries):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    def queries(**kwargs):
        with CaptureQueriesContext(connection) as seen:
            assert claim(**kwargs) is None
        return len(seen)

    claim(chassis_no="WARM-1", code="x")  # settings are read once and cached
    unknown = queries(chassis_no="NOPE-1", code="x")
    wrong = queries(code="WRONG-CODE")
    ChassisMaster.objects.filter(pk=sold.chassis.pk).update(approval_status="DRAFT")
    draft = queries(code="WRONG-CODE")
    ChassisMaster.objects.filter(pk=sold.chassis.pk).update(
        approval_status="APPROVED", frozen_at=timezone.now()
    )
    for _ in range(6):
        claim(code="WRONG-CODE")
    already_frozen = queries(code="WRONG-CODE")
    assert unknown == wrong == draft == already_frozen


def test_a_staff_change_of_the_sale_fields_closes_the_sale_record(sold, admin, acme):
    chassis_services.set_sale(actor=admin, chassis=sold.chassis, sale_code="STAFF-CODE-1")
    assert not sold.chassis.sales.filter(is_current=True).exists()
    assert code_of(lambda: sales.reprint(maker=acme, chassis=sold.chassis)) == "CHASSIS_NO_SALE"
    assert claim(code=sold.code) is None and claim(code="STAFF-CODE-1") is not None
