"""X13.1: batches, the state of a tag, binding, blocking; every write is audited."""

import uuid

import pytest
from django.db import IntegrityError, transaction

from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import AuditLog
from apps.tags import keys, services, simulator, supplier
from apps.tags.enums import BoundType, EventType, TagKind, TagStatus
from apps.tags.models import Tag, TagEvent

pytestmark = pytest.mark.django_db


def code_of(call):
    with pytest.raises(BusinessRuleError) as exc:
        call()
    return exc.value.code


def order(actor, **kw):
    args = {
        "kind": TagKind.CHASSIS_CHIP,
        "supplier": keys.TEST_SUPPLIER,
        "key_id": keys.TEST_KEY_ID,
        "quantity": 2,
    }
    return services.create_batch(actor=actor, **{**args, **kw})


def test_batch_numbers_run_on_and_the_order_is_audited(actor):
    one, two = order(actor), order(actor)
    assert one.batch_no.startswith("TB-") and one.batch_no.endswith("-0001")
    assert two.batch_no.endswith("-0002")
    row = AuditLog.objects.get(entity="tags.batch", entity_id=one.pk, action=AuditAction.CREATE)
    assert row.after and row.after["quantity"] == 2 and row.actor_user == actor


@pytest.mark.parametrize(
    "bad",
    [
        {"quantity": 0},
        {"quantity": None},
        {"kind": "WHEEL"},
        {"supplier": "  "},
        {"uids": ["04AABBCCDD0001", "04AABBCCDD0001"]},
        {"uids": ["04AABBCCDD0001"], "quantity": 5},
    ],
)
def test_a_batch_that_makes_no_sense_is_refused(actor, bad):
    assert code_of(lambda: order(actor, **bad)) == "TAG_BATCH_INVALID"


def test_a_uid_is_normalised_and_checked(actor):
    batch = order(actor, uids=["04:aa-bb cc dd 00 01"], quantity=None)
    assert batch.tags.get().uid == "04AABBCCDD0001"
    assert code_of(lambda: order(actor, uids=["04AABBCCDD00"], quantity=None)) == "TAG_UID_INVALID"
    with pytest.raises(ConflictError):
        order(actor, uids=["04AABBCCDD0001"], quantity=None)


def test_a_batch_needs_a_key_the_server_has(actor, settings):
    assert code_of(lambda: order(actor, key_id="NOPE")) == "TAG_KEY_UNKNOWN"
    # a UHF batch needs a key set that has a UHF key; the test set has one
    assert order(actor, kind=TagKind.PLATE_UHF).kind == TagKind.PLATE_UHF
    settings.TAG_SIMULATOR_ENABLED = False
    assert code_of(lambda: order(actor)) == "TAG_KEYS_NOT_CONFIGURED"


# ------------------------------------------------------------------ one tag


@pytest.fixture
def chip(chips):
    return chips[0]


def test_a_chip_is_issued_once(chip, actor):
    assert services.issue(actor=actor, tag=chip).status == TagStatus.ISSUED
    assert code_of(lambda: services.issue(actor=actor, tag=chip)) == "TAG_STATE"
    assert TagEvent.objects.filter(tag=chip, type=EventType.ISSUE).count() == 1


def test_a_chip_is_bound_once_and_to_the_right_kind_of_object(chip, actor):
    chassis = uuid.uuid4()
    assert code_of(
        lambda: services.bind(actor=actor, tag=chip, bound_type=BoundType.PLATE, bound_id=chassis)
    ) == ("TAG_STATE")  # a chassis chip is bound to a chassis
    bound = services.bind(actor=actor, tag=chip, bound_type=BoundType.CHASSIS, bound_id=chassis)
    assert (bound.status, bound.bound_type, bound.bound_id) == (
        TagStatus.INSTALLED,
        "CHASSIS",
        chassis,
    )
    assert bound.bound_at and TagEvent.objects.filter(tag=chip, type=EventType.INSTALL).exists()
    with pytest.raises(ConflictError):
        services.bind(actor=actor, tag=chip, bound_type=BoundType.CHASSIS, bound_id=uuid.uuid4())
    assert AuditLog.objects.filter(
        entity="tags.tag", entity_id=chip.pk, action=AuditAction.UPDATE
    ).exists()


def test_a_plate_tag_becomes_bound_and_a_blocked_chip_cannot_be_bound(actor, chip):
    plates = simulator.make_batch(actor=actor, kind=TagKind.PLATE_NFC, quantity=1).tags.get()
    assert services.bind(
        actor=actor, tag=plates, bound_type=BoundType.PLATE, bound_id=uuid.uuid4()
    ).status == (TagStatus.BOUND)
    services.block(actor=actor, tag=chip, reason="lost")
    assert code_of(
        lambda: services.bind(
            actor=actor, tag=chip, bound_type=BoundType.CHASSIS, bound_id=uuid.uuid4()
        )
    ) == ("TAG_STATE")


def test_a_chassis_has_one_live_chip_and_a_replacement_follows_a_block(chips, actor):
    chassis = uuid.uuid4()
    services.bind(actor=actor, tag=chips[0], bound_type=BoundType.CHASSIS, bound_id=chassis)
    with pytest.raises(ConflictError):
        services.bind(actor=actor, tag=chips[1], bound_type=BoundType.CHASSIS, bound_id=chassis)
    services.block(actor=actor, tag=chips[0], reason="damaged")
    services.bind(actor=actor, tag=chips[1], bound_type=BoundType.CHASSIS, bound_id=chassis)
    # the old chip keeps its reference as history, but cannot come back while the new one stands
    with pytest.raises(ConflictError):
        services.unblock(actor=actor, tag=chips[0], reason="found it")
    chips[0].refresh_from_db()
    assert chips[0].status == TagStatus.BLOCKED


def test_the_database_itself_refuses_two_live_chips_for_one_chassis(chips, actor):
    chassis = uuid.uuid4()
    Tag.objects.filter(pk=chips[0].pk).update(bound_type="CHASSIS", bound_id=chassis)
    with pytest.raises(IntegrityError), transaction.atomic():
        Tag.objects.filter(pk=chips[1].pk).update(bound_type="CHASSIS", bound_id=chassis)
    with pytest.raises(IntegrityError), transaction.atomic():  # a type without an id
        Tag.objects.filter(pk=chips[2].pk).update(bound_type="CHASSIS")


def test_blocking_needs_a_reason_and_unblocking_restores_the_state(chip, actor):
    services.issue(actor=actor, tag=chip)
    assert (
        code_of(lambda: services.block(actor=actor, tag=chip, reason="  ")) == "TAG_REASON_REQUIRED"
    )
    blocked = services.block(actor=actor, tag=chip, reason="reported stolen")
    assert (blocked.status, blocked.status_before_block) == (TagStatus.BLOCKED, TagStatus.ISSUED)
    assert code_of(lambda: services.block(actor=actor, tag=chip, reason="again")) == "TAG_STATE"
    assert (
        code_of(lambda: services.unblock(actor=actor, tag=chip, reason="")) == "TAG_REASON_REQUIRED"
    )
    restored = services.unblock(actor=actor, tag=chip, reason="found")
    assert (restored.status, restored.status_before_block) == (TagStatus.ISSUED, "")
    assert code_of(lambda: services.unblock(actor=actor, tag=chip, reason="again")) == "TAG_STATE"
    notes = list(
        TagEvent.objects.filter(tag=chip, type__in=["BLOCK", "UNBLOCK"]).values_list(
            "data__note", flat=True
        )
    )
    assert sorted(notes) == ["found", "reported stolen"]
    actions = set(
        AuditLog.objects.filter(entity="tags.tag", entity_id=chip.pk).values_list(
            "action", flat=True
        )
    )
    assert {AuditAction.SUSPEND, AuditAction.REINSTATE} <= actions


def test_an_alarm_that_finds_the_tag_already_blocked_changes_nothing(chip, actor):
    services.block(actor=actor, tag=chip, reason="lost")
    events = TagEvent.objects.count()
    assert (
        services.block(actor=None, tag=chip, reason="CLONE_BAD_CMAC", automatic=True).status
        == TagStatus.BLOCKED
    )
    assert TagEvent.objects.count() == events


def test_the_simulator_is_refused_where_it_is_off(actor, settings):
    settings.TAG_SIMULATOR_ENABLED = False
    assert code_of(
        lambda: simulator.make_batch(actor=actor, kind=TagKind.CHASSIS_CHIP, quantity=1)
    ) == ("TAG_SIMULATOR_OFF")
    with pytest.raises(BusinessRuleError):
        simulator.require_enabled()


def test_a_uhf_uid_must_be_a_twelve_byte_tid(actor):
    """X13.1 review: UHF keys are diversified from a 12-byte TID only."""
    assert (
        code_of(
            lambda: order(actor, kind=TagKind.PLATE_UHF, uids=["E2801234AABBCCDD"], quantity=None)
        )
        == "TAG_UID_INVALID"
    )


def test_importing_a_manifest_does_not_unblock_a_blocked_blank_tag(actor):
    uids = ["04AABBCCDD0001", "04AABBCCDD0002"]
    batch = order(actor, kind=TagKind.CHASSIS_CHIP, uids=uids, quantity=None)
    services.export_batch(actor=actor, batch=batch, host="x.test")
    blank = Tag.objects.get(uid=uids[0])
    assert blank.status == TagStatus.BLANK
    services.block(actor=actor, tag=blank, reason="lost in transit")
    manifest = supplier.sign_manifest(
        batch.supplier,
        {"batch": batch.batch_no, "kind": batch.kind, "tags": [{"uid": u} for u in uids]},
    )
    services.import_manifest(actor=actor, batch=batch, data=manifest)
    blank.refresh_from_db()
    assert blank.status == TagStatus.BLOCKED
    assert Tag.objects.get(uid=uids[1]).status == TagStatus.PERSONALISED
