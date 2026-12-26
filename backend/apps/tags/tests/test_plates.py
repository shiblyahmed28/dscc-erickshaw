# ruff: noqa: F811  (fixtures are imported and used by name)
"""X13.3: smart plates: the tags of a plate from the order to the vehicle, the three-way check
that gates the handover, the levels of a check, the replacement plate and the old plates."""

import re
import uuid

import pytest
from django.core import mail
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import settings_registry, settings_store
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import EventLog
from apps.fleet.models import ChassisMaster, QrToken
from apps.tags import chips, plates, simulator
from apps.tags import services as tag_services
from apps.tags.enums import (
    BoundType,
    CheckLevel,
    PlateOrderKind,
    PlateOrderStatus,
    TagKind,
    TagStatus,
)
from apps.tags.models import PlateOrder, Tag
from apps.workflow import handover, issuance
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401  (fixtures)
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def fees(db, masters):
    call_command("seed_rules", verbosity=0)
    call_command("seed_fees", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)


@pytest.fixture
def issued(world, person, django_capture_on_commit_callbacks, object_store):
    app, _ = approved(world, person, django_capture_on_commit_callbacks)
    reg = issuance.issue_registration(application_id=app.pk)
    assert reg is not None
    owner = reg.owner_person
    owner.email = "owner133@example.com"
    owner.mobile = "01712345133"
    owner.save()
    return reg


@pytest.fixture
def desk(person):
    return person("collection_desk")


@pytest.fixture
def tags(desk):
    """Personalised plate NFC, plate UHF and body UHF tags (the real supplier flow)."""
    made: dict[str, list[Tag]] = {}
    for kind in (TagKind.PLATE_NFC, TagKind.PLATE_UHF, TagKind.BODY_UHF):
        batch = simulator.make_batch(actor=desk, kind=kind, quantity=4)
        made[kind] = list(batch.tags.order_by("uid"))
    return made


def set_setting(key, value):
    definition = settings_registry.get_def(key)
    assert definition is not None
    settings_store.save_current(key, value, group=definition.group)


def qr_of(reg) -> str:
    return f"https://officer.test/q/{plates.live_token(reg)}"


def arrive(desk, order, qr=None, nfc=None, uhf=None):
    """The plate arrives from the maker: its own QR, NFC and UHF."""
    order = PlateOrder.objects.get(pk=order.pk)
    return plates.bind_arrived(
        actor=desk,
        order=order,
        qr=qr or qr_of(order.registration),
        nfc_url=nfc or simulator.tap(order.nfc_tag),
        uhf=uhf or simulator.read(order.uhf_tag),
    )


def photo_of(desk):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from apps.core import files
    from apps.core.enums import FilePurpose
    from apps.fleet.tests.chassis_helpers import jpeg

    return files.upload(
        actor=desk,
        uploaded_file=SimpleUploadedFile("fit.jpg", jpeg()),
        purpose=FilePurpose.VEHICLE_PHOTO,
        app="fleet",
    ).pk


def chassis_chip_of(reg, desk):
    """The vehicle's chassis chip, bound (a chassis master is made if the fixture has none)."""
    vehicle = reg.vehicle
    master = ChassisMaster.objects.filter(pk=vehicle.chassis_master_id).first()
    if master is None:
        master = ChassisMaster.objects.filter(vehicles__pk=vehicle.pk).first()
    assert master is not None, "the fixture vehicle has no chassis master"
    batch = simulator.make_batch(actor=desk, kind=TagKind.CHASSIS_CHIP, quantity=1)
    tag = batch.tags.get()
    tag_services.issue(actor=desk, tag=tag)
    tag_services.install(actor=desk, tag=tag)
    tag_services.bind(actor=desk, tag=tag, bound_type=BoundType.CHASSIS, bound_id=master.pk)
    return Tag.objects.get(pk=tag.pk)


def code_of(call) -> str:
    with pytest.raises((BusinessRuleError, ConflictError)) as e:
        call()
    return e.value.code


# ------------------------------------------------------------------ the order


def test_an_order_draws_the_tags_from_stock_and_makes_the_makers_print_file(
    issued, desk, tags, object_store
):
    order = plates.create_order(actor=desk, registration=issued)
    assert order.status == PlateOrderStatus.ORDERED and order.kind == PlateOrderKind.NEW
    assert order.order_no.startswith("PLO-") and order.qr_token == plates.live_token(issued)
    assert order.body_tag is None  # BODY_TAG_REQUIRED is off
    assert {order.nfc_tag.status, order.uhf_tag.status} == {TagStatus.ISSUED}
    assert (
        order.print_file_id is not None
        and order.print_file is not None
        and order.print_file.object_key in object_store
    )
    # a second order for the same registration is refused, whoever asks
    assert code_of(lambda: plates.create_order(actor=desk, registration=issued)) == (
        "PLATE_ORDER_EXISTS"
    )
    assert plates.ensure_order(actor=desk, registration=issued) == order  # idempotent


def test_a_body_sticker_is_drawn_too_when_the_setting_asks_for_it(issued, desk, tags):
    set_setting("BODY_TAG_REQUIRED", True)
    order = plates.create_order(actor=desk, registration=issued)
    assert order.body_tag is not None and order.body_tag.kind == TagKind.BODY_UHF


def test_without_stock_nothing_is_drawn_and_the_automatic_order_does_not_fail(issued, desk):
    assert code_of(lambda: plates.create_order(actor=desk, registration=issued)) == (
        "PLATE_NO_STOCK"
    )
    assert plates.ensure_order(actor=desk, registration=issued) is None
    assert not PlateOrder.objects.exists()
    # a simulated tag is stock only while the simulator is on (production never uses one)


def test_the_order_is_made_when_the_registration_is_issued_by_the_setting(
    world, person, desk, tags, django_capture_on_commit_callbacks, object_store
):
    set_setting("SMART_PLATE_FROM", "2000-01-01")
    app, _ = approved(world, person, django_capture_on_commit_callbacks)
    with django_capture_on_commit_callbacks(execute=True):
        reg = issuance.issue_registration(application_id=app.pk)
    assert PlateOrder.objects.filter(registration=reg, kind=PlateOrderKind.NEW).exists()


def test_nothing_is_ordered_before_the_cut_over_date(issued, desk, tags):
    plates.on_registration_issued(
        code="registration.issued", payload={"registration_id": issued.pk}, log_id=0
    )
    assert not PlateOrder.objects.exists()
    set_setting("SMART_PLATE_FROM", "2000-01-01")
    set_setting("PLATE_BIND_AT", "HANDOVER")  # then the issue does not draw them either
    plates.on_registration_issued(
        code="registration.issued", payload={"registration_id": issued.pk}, log_id=0
    )
    assert not PlateOrder.objects.exists()


# ------------------------------------------------------------------ binding when the plate arrives


def test_the_arriving_plate_is_bound_to_its_registration_and_never_rebound(issued, desk, tags):
    order = plates.create_order(actor=desk, registration=issued)
    done = arrive(desk, order)
    assert done.status == PlateOrderStatus.BOUND and done.bound_by == desk
    for tag in (done.nfc_tag, done.uhf_tag):
        tag.refresh_from_db()
        assert (tag.bound_type, tag.bound_id, tag.status) == (
            BoundType.PLATE,
            issued.pk,
            TagStatus.BOUND,
        )
    assert plates.is_smart(issued)
    # binding again: the order is no longer open, and a bound tag is never moved
    assert code_of(lambda: arrive(desk, done)) == "PLATE_ORDER_STATE"
    assert (
        code_of(
            lambda: tag_services.bind(
                actor=desk, tag=done.nfc_tag, bound_type=BoundType.PLATE, bound_id=issued.pk
            )
        )
        == "TAG_ALREADY_BOUND"
    )


@pytest.mark.parametrize(
    ("what", "code"),
    [
        ("qr_other", "PLATE_QR_INVALID"),  # a QR that is not this registration's
        ("qr_junk", "PLATE_QR_INVALID"),
        ("nfc_other_tag", "PLATE_TAG_MISMATCH"),  # a real plate NFC, but not the one ordered
        ("nfc_clone", "PLATE_CHECK_FAILED"),
        ("nfc_tamper", "PLATE_CHECK_FAILED"),
        ("uhf_other_tag", "PLATE_TAG_MISMATCH"),
        ("uhf_wrong_answer", "PLATE_CHECK_FAILED"),
    ],
)
def test_a_wrong_qr_or_tag_binds_nothing(issued, desk, tags, what, code):
    order = plates.create_order(actor=desk, registration=issued)
    spare_nfc = next(t for t in tags[TagKind.PLATE_NFC] if t.pk != order.nfc_tag_id)
    spare_uhf = next(t for t in tags[TagKind.PLATE_UHF] if t.pk != order.uhf_tag_id)
    args: dict = {}
    if what == "qr_other":
        args["qr"] = "https://officer.test/q/not-this-registrations-token"
    elif what == "qr_junk":
        args["qr"] = "hello"
    elif what == "nfc_other_tag":
        tag_services.issue(actor=desk, tag=spare_nfc)
        args["nfc"] = simulator.tap(spare_nfc)
    elif what == "nfc_clone":
        args["nfc"] = simulator.tap(order.nfc_tag, bad="wrong_cmac")
    elif what == "nfc_tamper":
        args["nfc"] = simulator.tap(order.nfc_tag, bad="tamper_open")
    elif what == "uhf_other_tag":
        tag_services.issue(actor=desk, tag=spare_uhf)
        args["uhf"] = simulator.read(spare_uhf)
    elif what == "uhf_wrong_answer":
        args["uhf"] = simulator.read(order.uhf_tag, bad="wrong_answer")
    assert code_of(lambda: arrive(desk, order, **args)) == code
    assert PlateOrder.objects.get(pk=order.pk).status == PlateOrderStatus.ORDERED
    assert not Tag.objects.filter(bound_type=BoundType.PLATE, bound_id=issued.pk).exists()


# ------------------------------------------------------------------ fitting and the handover gate


def fit_args(desk, order, **over):
    args = {
        "qr": qr_of(order.registration),
        "nfc_url": simulator.tap(Tag.objects.get(pk=order.nfc_tag_id)),
        "photo_id": photo_of(desk),
    }
    args.update(over)
    return args


def test_the_handover_waits_for_the_three_way_check_of_a_smart_plate(
    issued, desk, tags, object_store
):
    chip = chassis_chip_of(issued, desk)
    order = arrive(desk, plates.create_order(actor=desk, registration=issued))
    row = handover.start(actor=desk, registration=issued, channel="EMAIL")
    found = re.search(r"\b(\d{6})\b", str(mail.outbox[-1].body))
    assert found is not None
    code = found.group(1)
    assert (
        code_of(lambda: handover.verify(actor=desk, handover=row, code=code, items=["BLUE_BOOK"]))
        == "PLATE_THREE_WAY_REQUIRED"
    )
    # the chassis has a chip: the plate alone is not enough
    assert code_of(lambda: plates.fit(actor=desk, order=order, **fit_args(desk, order))) == (
        "PLATE_CHIP_TAP_REQUIRED"
    )
    result = plates.fit(
        actor=desk, order=order, **fit_args(desk, order, chassis_url=simulator.tap(chip))
    )
    assert result["ok"] and result["level"] == CheckLevel.QR_NFC_CHIP and result["chip_required"]
    fitted = PlateOrder.objects.get(pk=order.pk)
    assert fitted.status == PlateOrderStatus.FITTED and fitted.fit_photo_id
    assert fitted.fit_check["level"] == CheckLevel.QR_NFC_CHIP
    done = handover.verify(actor=desk, handover=row, code=code, items=["BLUE_BOOK"])
    assert done.status == "DELIVERED"


def test_with_the_chip_switch_off_the_fitting_needs_no_chassis_chip_tap(issued, desk, tags):
    """X16 (audit): the three-way check is one of the chip checks the switch turns off."""
    from apps.core import settings_store

    chassis_chip_of(issued, desk)
    settings_store.save_current(
        "CHASSIS_PROTECT_CHIP", False, group="chassis", actor=None, reason="test"
    )
    order = arrive(desk, plates.create_order(actor=desk, registration=issued))
    result = plates.fit(actor=desk, order=order, **fit_args(desk, order))
    assert result["ok"] and not result["chip_required"]
    assert result["level"] == CheckLevel.QR_NFC
    assert not plates.gate_blocks(issued)


def test_a_chassis_without_a_chip_passes_the_check_at_the_plate_level(issued, desk, tags):
    order = arrive(desk, plates.create_order(actor=desk, registration=issued))
    result = plates.fit(actor=desk, order=order, **fit_args(desk, order))
    assert result["ok"] and result["level"] == CheckLevel.QR_NFC and not result["chip_required"]
    assert not plates.gate_blocks(issued)


def test_a_registration_without_an_order_is_an_old_plate_and_the_gate_is_open(issued):
    assert not plates.gate_blocks(issued) and not plates.is_smart(issued)
    plates.gate(issued)  # does not raise


@pytest.mark.parametrize(
    ("how", "reason"),
    [
        ("other_plate", "CONTEXT_MISMATCH"),  # a plate NFC of another registration
        ("clone", "CLONE_BAD_CMAC"),
        ("tamper", "TAMPER_OPEN"),
        ("swapped_chip", "CONTEXT_MISMATCH"),  # a chassis chip that is not this vehicle's
    ],
)
def test_each_way_the_fitting_check_fails_it_stays_open_and_alerts(
    issued, desk, tags, how, reason, django_capture_on_commit_callbacks
):
    chip = chassis_chip_of(issued, desk)
    order = arrive(desk, plates.create_order(actor=desk, registration=issued))
    args = fit_args(desk, order, chassis_url=simulator.tap(chip))
    if how == "other_plate":
        # a genuine plate NFC, bound to some other registration
        other = next(t for t in tags[TagKind.PLATE_NFC] if t.pk != order.nfc_tag_id)
        tag_services.issue(actor=desk, tag=other)
        import uuid

        tag_services.bind(actor=desk, tag=other, bound_type=BoundType.PLATE, bound_id=uuid.uuid4())
        args["nfc_url"] = simulator.tap(Tag.objects.get(pk=other.pk))
    elif how == "clone":
        args["nfc_url"] = simulator.tap(order.nfc_tag, bad="wrong_cmac")
    elif how == "tamper":
        args["nfc_url"] = simulator.tap(order.nfc_tag, bad="tamper_open")
    elif how == "swapped_chip":
        foreign = simulator.make_batch(actor=desk, kind=TagKind.CHASSIS_CHIP, quantity=1).tags.get()
        tag_services.issue(actor=desk, tag=foreign)
        import uuid

        tag_services.install(actor=desk, tag=foreign)
        tag_services.bind(
            actor=desk, tag=foreign, bound_type=BoundType.CHASSIS, bound_id=uuid.uuid4()
        )
        args["chassis_url"] = simulator.tap(Tag.objects.get(pk=foreign.pk))
    with django_capture_on_commit_callbacks(execute=True):
        result = plates.fit(actor=desk, order=order, **args)
    assert not result["ok"] and result["reason"] == reason and not result["retry"]
    assert PlateOrder.objects.get(pk=order.pk).status == PlateOrderStatus.BOUND
    assert plates.gate_blocks(issued)  # the handover stays shut
    assert EventLog.objects.filter(code="plate.mismatch").exists()


def test_a_tap_that_proves_nothing_is_a_retry_not_a_failure(issued, desk, tags):
    order = arrive(desk, plates.create_order(actor=desk, registration=issued))
    result = plates.fit(actor=desk, order=order, **fit_args(desk, order, nfc_url="hello"))
    assert result["retry"] and not result["ok"]
    assert not EventLog.objects.filter(code="plate.mismatch").exists()
    assert PlateOrder.objects.get(pk=order.pk).status == PlateOrderStatus.BOUND


def test_the_fitting_needs_a_photo_and_this_plates_own_qr(issued, desk, tags):
    order = arrive(desk, plates.create_order(actor=desk, registration=issued))
    assert (
        code_of(lambda: plates.fit(actor=desk, order=order, **fit_args(desk, order, photo_id=None)))
        == "PLATE_PHOTO_REQUIRED"
    )
    assert (
        code_of(
            lambda: plates.fit(
                actor=desk, order=order, **fit_args(desk, order, qr="https://x/q/zzz")
            )
        )
        == "PLATE_QR_INVALID"
    )
    assert (
        code_of(
            lambda: (
                plates.fit(
                    actor=desk, order=PlateOrder.objects.get(pk=order.pk), **fit_args(desk, order)
                )
                and plates.fit(actor=desk, order=order, **fit_args(desk, order))
            )
        )
        == "PLATE_ORDER_STATE"
    )  # fitted once; a second fitting is refused


# ------------------------------------------------------------------ the levels of a check


def test_a_qr_alone_shows_the_registration_and_says_rfid_was_not_checked(issued, desk, tags):
    arrive(desk, plates.create_order(actor=desk, registration=issued))
    got = plates.check(actor=desk, qr=qr_of(issued))
    assert got["level"] == CheckLevel.QR_ONLY and not got["rfid_checked"] and got["ok"]
    assert got["registration"]["registration_no"] == issued.registration_no and got["smart"]


def test_the_plate_nfc_raises_the_check_to_the_second_level_and_the_chip_to_the_third(
    issued, desk, tags
):
    chip = chassis_chip_of(issued, desk)
    order = arrive(desk, plates.create_order(actor=desk, registration=issued))
    nfc = lambda: simulator.tap(Tag.objects.get(pk=order.nfc_tag_id))  # noqa: E731
    two = plates.check(actor=desk, qr=qr_of(issued), nfc_url=nfc())
    assert two["level"] == CheckLevel.QR_NFC and two["ok"] and two["rfid_checked"]
    three = plates.check(
        actor=desk, qr=qr_of(issued), nfc_url=nfc(), chassis_url=simulator.tap(chip)
    )
    assert three["level"] == CheckLevel.QR_NFC_CHIP and three["ok"]
    # the chip alone, without the plate's NFC, never reaches the third level
    only_chip = plates.check(actor=desk, qr=qr_of(issued), chassis_url=simulator.tap(chip))
    assert only_chip["level"] == CheckLevel.QR_ONLY


def test_a_plate_from_another_registration_a_clone_and_an_unknown_qr_each_fail_with_a_reason(
    issued, desk, tags
):
    order = arrive(desk, plates.create_order(actor=desk, registration=issued))
    unknown = plates.check(actor=desk, qr="https://officer.test/q/none-such")
    assert (
        not unknown["ok"] and unknown["reason"] == "QR_UNKNOWN" and unknown["registration"] is None
    )
    clone = plates.check(
        actor=desk, qr=qr_of(issued), nfc_url=simulator.tap(order.nfc_tag, bad="wrong_cmac")
    )
    assert not clone["ok"] and clone["reason"] == "CLONE_BAD_CMAC"
    assert clone["level"] == CheckLevel.QR_ONLY
    assert Tag.objects.get(pk=order.nfc_tag_id).status == TagStatus.BLOCKED  # the clone alarm


def test_a_blocked_plate_fails_and_an_old_plate_is_called_old(issued, desk, tags):
    old = plates.check(actor=desk, qr=qr_of(issued))
    assert old["old_plate"] and not old["smart"]
    order = arrive(desk, plates.create_order(actor=desk, registration=issued))
    tag_services.block(actor=desk, tag=order.nfc_tag, reason="lost")
    got = plates.check(
        actor=desk, qr=qr_of(issued), nfc_url=simulator.tap(Tag.objects.get(pk=order.nfc_tag_id))
    )
    assert not got["ok"] and got["reason"] == "TAG_BLOCKED"


def test_the_plate_check_endpoint_needs_the_right_and_answers_an_out_of_scope_plate_as_unknown(
    issued, desk, tags, django_user_model, grant
):
    order = arrive(desk, plates.create_order(actor=desk, registration=issued))
    stranger = django_user_model.objects.create_user(
        "plate-stranger@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    c = APIClient()
    c.force_authenticate(stranger)
    url = "/api/v1/tags/plates/check/"
    assert c.post(url, {"qr": qr_of(issued)}, format="json").status_code == 403
    grant(stranger, "tags.verify")  # the right, but no vehicle in scope (no page.vehicles)
    got = c.post(url, {"qr": qr_of(issued), "nfc_url": simulator.tap(order.nfc_tag)}, format="json")
    assert got.status_code == 200 and got.data["reason"] == "QR_UNKNOWN"
    assert got.data["registration"] is None


# ---- a duplicate plate and old plates


def test_a_duplicate_plate_blocks_the_old_tags_and_orders_new_ones(issued, desk, tags):
    first = arrive(desk, plates.create_order(actor=desk, registration=issued))
    plates.fit(actor=desk, order=first, **fit_args(desk, first))
    old_qr = qr_of(issued)
    issuance.reissue_qr(registration=issued, reason="Duplicate plate issued", actor=desk)
    second = plates.replace_for_duplicate(actor=desk, registration=issued)
    assert second is not None and second.kind == PlateOrderKind.REPLACEMENT
    for tag in (first.nfc_tag, first.uhf_tag):
        assert Tag.objects.get(pk=tag.pk).status == TagStatus.BLOCKED
    assert second.nfc_tag_id != first.nfc_tag_id and second.qr_token == plates.live_token(issued)
    # the lost plate: its QR no longer resolves and its (blocked) NFC fails
    assert plates.check(actor=desk, qr=old_qr)["reason"] == "QR_UNKNOWN"
    # the new plate is bound and fitted like the first; the handover gate is not involved
    arrive(desk, second)
    assert plates.fit(actor=desk, order=second, **fit_args(desk, second))["ok"]
    assert not plates.gate_blocks(issued)


def test_a_duplicate_plate_before_the_handover_does_not_open_the_handover_gate(issued, desk, tags):
    """Audit X13: a duplicate plate cancels the unfitted new order and orders a replacement; the
    handover must still wait for a three-way check, or it would pass with none."""
    first = arrive(desk, plates.create_order(actor=desk, registration=issued))
    assert plates.gate_blocks(issued)
    second = plates.replace_for_duplicate(actor=desk, registration=issued)
    assert second is not None and second.kind == PlateOrderKind.REPLACEMENT
    assert PlateOrder.objects.get(pk=first.pk).status == PlateOrderStatus.CANCELLED
    assert plates.gate_blocks(issued)  # shut until the replacement is fitted
    arrive(desk, second)
    assert plates.fit(actor=desk, order=second, **fit_args(desk, second))["ok"]
    assert not plates.gate_blocks(issued)


def test_the_cancelled_order_of_a_duplicate_plate_is_audited(issued, desk, tags):
    from apps.core.models import AuditLog

    first = arrive(desk, plates.create_order(actor=desk, registration=issued))
    plates.replace_for_duplicate(actor=desk, registration=issued)
    row = AuditLog.objects.filter(entity="tags.plate_order", entity_id=str(first.pk)).latest("at")
    assert row.after and row.after["status"] == PlateOrderStatus.CANCELLED


def test_a_blocked_plate_on_the_road_raises_the_mismatch_alert(
    issued, desk, tags, django_capture_on_commit_callbacks
):
    order = arrive(desk, plates.create_order(actor=desk, registration=issued))
    tag_services.block(actor=desk, tag=order.nfc_tag, reason="lost")
    with django_capture_on_commit_callbacks(execute=True):
        got = plates.check(
            actor=desk,
            qr=qr_of(issued),
            nfc_url=simulator.tap(Tag.objects.get(pk=order.nfc_tag_id)),
        )
    assert got["reason"] == "TAG_BLOCKED"
    assert EventLog.objects.filter(code="plate.mismatch").exists()


def test_a_plate_on_order_is_not_listed_as_an_old_plate(issued, desk, tags):
    plates.create_order(actor=desk, registration=issued)  # ordered, not yet arrived
    assert list(plates.old_plates()) == []


def test_a_duplicate_plate_of_an_old_plate_stays_old_until_smart_plates_start(issued, desk, tags):
    assert plates.replace_for_duplicate(actor=desk, registration=issued) is None
    set_setting("SMART_PLATE_FROM", "2000-01-01")  # smart plates on: the duplicate is smart
    made = plates.replace_for_duplicate(actor=desk, registration=issued)
    assert made is not None and made.kind == PlateOrderKind.REPLACEMENT


def test_the_old_plates_are_listed_and_the_deadline_marks_them_due(issued, desk, tags):
    assert list(plates.old_plates()) == [issued]
    assert list(plates.old_plates(overdue_only=True)) == []  # no deadline set
    set_setting("SMART_PLATE_DEADLINE", "2000-01-01")
    assert list(plates.old_plates(overdue_only=True)) == [issued] and plates.past_deadline()
    arrive(desk, plates.create_order(actor=desk, registration=issued))
    assert list(plates.old_plates()) == []  # it now has a chipped plate


# ------------------------------------------------------------------ the API


def test_the_plate_desk_api_orders_binds_fits_and_serves_the_print_file(
    issued, desk, tags, object_store
):
    c = APIClient()
    c.force_authenticate(desk)
    made = c.post(
        "/api/v1/tags/plate-orders/", {"registration_no": issued.registration_no}, format="json"
    )
    assert made.status_code == 201, made.data
    order = PlateOrder.objects.get(pk=made.data["id"])
    assert made.data["status"] == "ORDERED" and made.data["nfc_uid"] == order.nfc_tag.uid
    assert c.get(f"/api/v1/tags/plate-orders/{order.pk}/pdf/").data["url"].startswith("http")
    nfc = simulator.tap(order.nfc_tag)
    uhf = simulator.read(order.uhf_tag)
    bound = c.post(
        f"/api/v1/tags/plate-orders/{order.pk}/bind/",
        {
            "qr": qr_of(issued),
            "nfc_url": nfc,
            "uhf": {
                "tid": uhf.tid,
                "epc": uhf.epc,
                "challenge": (uhf.challenge or b"").hex(),
                "response": (uhf.response or b"").hex(),
            },
        },
        format="json",
    )
    assert bound.status_code == 200 and bound.data["status"] == "BOUND"
    fit = c.post(
        f"/api/v1/tags/plate-orders/{order.pk}/fit/",
        {
            "qr": qr_of(issued),
            "nfc_url": simulator.tap(Tag.objects.get(pk=order.nfc_tag_id)),
            "photo": str(photo_of(desk)),
        },
        format="json",
    )
    assert fit.status_code == 200 and fit.data["ok"] and fit.data["level"] == "QR_NFC"
    assert c.get("/api/v1/tags/plate-orders/?status=FITTED").data["count"] == 1
    assert c.get("/api/v1/tags/plates/old/").status_code == 200


def test_every_plate_endpoint_needs_its_permission(issued, desk, tags, django_user_model):
    nobody = django_user_model.objects.create_user(
        "plate-nobody@dscc.local", "pw-12345-test", user_type="STAFF"
    )
    c = APIClient()
    c.force_authenticate(nobody)
    for method, path in (
        ("get", "/api/v1/tags/plate-orders/"),
        ("post", "/api/v1/tags/plate-orders/"),
        ("get", "/api/v1/tags/plates/old/"),
        ("post", "/api/v1/tags/plates/check/"),
    ):
        assert getattr(c, method)(path, {}, format="json").status_code == 403, path


def test_every_write_of_the_plate_flow_is_audited(issued, desk, tags):
    from apps.core.models import AuditLog

    order = arrive(desk, plates.create_order(actor=desk, registration=issued))
    plates.fit(actor=desk, order=order, **fit_args(desk, order))
    rows = AuditLog.objects.filter(entity="tags.plate_order", entity_id=str(order.pk))
    assert rows.count() == 3  # created, bound, fitted
    assert QrToken.objects.filter(registration=issued, token=order.qr_token).exists()
    assert chips.RETRY_REASONS  # the plate check shares the chassis chip's retry rules


def test_a_chip_that_is_tapped_is_read_also_with_its_switch_off(issued, desk, tags):
    """X16 review: the switch decides whether a tap is needed, never whether it is believed."""
    chip = chassis_chip_of(issued, desk)
    order = arrive(desk, plates.create_order(actor=desk, registration=issued))
    settings_store.save_current("CHASSIS_PROTECT_CHIP", False, group="chassis", actor=None)
    nfc = simulator.tap(Tag.objects.get(pk=order.nfc_tag_id))
    good = plates.check(actor=desk, qr=qr_of(issued), nfc_url=nfc, chassis_url=simulator.tap(chip))
    assert good["level"] == CheckLevel.QR_NFC_CHIP and good["ok"] and not good["chip_required"]
    # the plate's own tag held up as the chassis chip
    wrong = simulator.tap(Tag.objects.get(pk=order.nfc_tag_id))
    bad = plates.check(actor=desk, qr=qr_of(issued), chassis_url=wrong)
    assert bad["ok"] is False and bad["legs"]["chip"]["reason"]


def test_another_vehicles_chip_fails_the_check_of_a_vehicle_without_one(
    issued, desk, tags, monkeypatch
):
    """B-133: the plate was moved to another vehicle and its chassis chip was tapped, but the
    record knows no chip for the plate's own vehicle: the tap was passed over in silence and the
    check was green."""
    alerts = []
    monkeypatch.setattr(plates, "_alert", lambda reg, reason, place, actor: alerts.append(reason))
    order = arrive(desk, plates.create_order(actor=desk, registration=issued))
    batch = simulator.make_batch(actor=desk, kind=TagKind.CHASSIS_CHIP, quantity=1)
    foreign = batch.tags.get()
    tag_services.issue(actor=desk, tag=foreign)
    tag_services.install(actor=desk, tag=foreign)
    tag_services.bind(actor=desk, tag=foreign, bound_type=BoundType.CHASSIS, bound_id=uuid.uuid4())
    args = fit_args(desk, order)
    result = plates.check(
        actor=desk, qr=args["qr"], nfc_url=args["nfc_url"], chassis_url=simulator.tap(foreign)
    )
    assert not result["ok"] and result["reason"] and result["legs"]["chip"]
    assert alerts == [result["reason"]]
