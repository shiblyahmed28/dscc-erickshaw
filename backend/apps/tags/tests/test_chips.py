# ruff: noqa: F811  (fixtures are imported and used by name)
"""X13.2: the chassis chips of the manufacturers: allocation within the model quota, hand-over,
install with the first tap, the chassis that needs a chip, replacement and the API."""

from datetime import timedelta

import pytest
from django.db import transaction
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import settings_services as setting_services
from apps.core import storage
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.fleet.models import ChassisMaster
from apps.fleet.tests.chassis_helpers import add, plate_photo
from apps.fleet.tests.test_manufacturer_portal import (  # noqa: F401  (fixtures and helpers)
    acme,
    admin,
    make_maker,
    maker_user,
    user,
)
from apps.fleet.tests.test_x54_chassis import model_with_quota, three  # noqa: F401
from apps.tags import chips, services, simulator
from apps.tags.enums import (
    AllocationStatus,
    BoundType,
    EventType,
    ReplacementStatus,
    TagKind,
    TagStatus,
)
from apps.tags.models import ChipAllocation, ChipAllocationLine, Tag, TagEvent

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def object_store(monkeypatch):
    objects: dict[str, bytes] = {}
    monkeypatch.setattr(
        storage, "put_object", lambda key, data, content_type: objects.__setitem__(key, data)
    )
    monkeypatch.setattr(
        storage,
        "presign_get",
        lambda key, name, **kw: (
            f"https://files.test/{key}",
            timezone.now() + timedelta(minutes=5),
        ),
    )
    return objects


@pytest.fixture
def dscc(staff):
    return staff("tags.view", "tags.verify", "tags.manage_batches", "tags.block", "tags.allocate")


@pytest.fixture
def stock(dscc):
    """Ten personalised, unissued chassis chips."""
    return list(
        simulator.make_batch(actor=dscc, kind=TagKind.CHASSIS_CHIP, quantity=10).tags.order_by(
            "created_at"
        )
    )


def code_of(call) -> str:
    with pytest.raises((BusinessRuleError, ConflictError)) as e:
        call()
    return e.value.code


def set_setting(actor, key, value):
    setting_services.change_setting(actor=actor, key=key, value=value, reason="test")


def received(dscc, user, acme, model, quantity=3):
    allocation = chips.create_allocation(actor=dscc, maker=acme, model=model, quantity=quantity)
    chips.hand_over(actor=dscc, allocation=allocation)
    return chips.receive(actor=user, maker=acme, allocation=allocation)


def install(user, acme, line, chassis_no="", photo=True):
    return chips.install(
        actor=user,
        maker=acme,
        url=simulator.tap(Tag.objects.get(pk=line.tag_id)),
        chassis_no=chassis_no,
        photo_id=plate_photo(user) if photo else None,
    )


def model_of(admin, acme):
    from apps.fleet.models import ApprovedModel

    return ApprovedModel.objects.get(manufacturer=acme, model_name="Rider")


# ------------------------------------------------------------------ allocation


def test_dscc_allocates_chips_with_numbers_from_the_pattern(dscc, admin, acme, three, stock):
    model = model_of(admin, acme)
    allocation = chips.create_allocation(actor=dscc, maker=acme, model=model, quantity=3)
    year = timezone.localdate().year
    assert allocation.allocation_no == f"CHA-{year}-000001"
    assert allocation.status == AllocationStatus.PREPARED and allocation.licence_id == three.pk
    numbers = sorted(allocation.lines.values_list("chassis_no", flat=True))
    # chassis numbers are stored normalised: upper case, no dashes or spaces (BUSINESS_RULES §9)
    assert numbers == [f"ACMERIDER{year}00000{i}" for i in (1, 2, 3)]
    assert allocation.pdf_file_id is not None
    # chips are still in DSCC's stock until the hand-over
    assert set(
        Tag.objects.filter(allocation_line__allocation=allocation).values_list("status", flat=True)
    ) == {TagStatus.PERSONALISED}
    chips.hand_over(actor=dscc, allocation=allocation)
    allocation.refresh_from_db()
    assert allocation.status == AllocationStatus.HANDED_OVER and allocation.handed_over_by == dscc
    assert set(
        Tag.objects.filter(allocation_line__allocation=allocation).values_list("status", flat=True)
    ) == {TagStatus.ISSUED}


def test_the_manufacturer_gives_the_numbers_when_dscc_does_not(dscc, admin, acme, three, stock):
    set_setting(dscc, "CHASSIS_NUMBER_ASSIGNED_BY_DSCC", False)
    allocation = chips.create_allocation(
        actor=dscc, maker=acme, model=model_of(admin, acme), quantity=2
    )
    assert not allocation.numbers_by_dscc
    assert set(allocation.lines.values_list("chassis_no", flat=True)) == {""}


def test_chips_never_exceed_the_model_quota_across_allocations(dscc, admin, acme, three, stock):
    model = model_of(admin, acme)  # quota 3
    chips.create_allocation(actor=dscc, maker=acme, model=model, quantity=2)
    assert (
        code_of(lambda: chips.create_allocation(actor=dscc, maker=acme, model=model, quantity=2))
        == "CHIP_ALLOCATION_OVER_QUOTA"
    )
    chips.create_allocation(actor=dscc, maker=acme, model=model, quantity=1)
    assert ChipAllocation.objects.count() == 2


def test_an_allocation_needs_stock_and_a_valid_model_licence(dscc, admin, acme, three, stock):
    model = model_of(admin, acme)
    # one chip of stock only
    for chip in stock[1:]:
        services.block(actor=dscc, tag=chip, reason="test")
    assert (
        code_of(lambda: chips.create_allocation(actor=dscc, maker=acme, model=model, quantity=2))
        == "CHIP_ALLOCATION_NO_STOCK"
    )
    assert ChipAllocation.objects.count() == 0 and not ChipAllocationLine.objects.exists()
    # another model has no licence
    from apps.fleet import services as fleet_services

    other = fleet_services.create_model(
        actor=admin, manufacturer_id=acme.pk, passenger_capacity=2, model_name="Cargo"
    )
    assert (
        code_of(lambda: chips.create_allocation(actor=dscc, maker=acme, model=other, quantity=1))
        == "CHIP_ALLOCATION_NO_LICENCE"
    )


def test_an_allocated_chip_is_not_stock_for_the_next_allocation(dscc, admin, acme, three, stock):
    model = model_of(admin, acme)
    first = chips.create_allocation(actor=dscc, maker=acme, model=model, quantity=2)
    set_setting(dscc, "CHASSIS_NUMBER_ASSIGNED_BY_DSCC", False)
    second = chips.create_allocation(actor=dscc, maker=acme, model=model, quantity=1)
    mine = set(first.lines.values_list("tag_id", flat=True))
    assert not mine & set(second.lines.values_list("tag_id", flat=True))


def test_chips_cannot_be_installed_before_the_manufacturer_signed_for_them(
    dscc, admin, acme, user, three, stock
):
    allocation = chips.create_allocation(
        actor=dscc, maker=acme, model=model_of(admin, acme), quantity=1
    )
    line = allocation.lines.get()
    assert code_of(lambda: install(user, acme, line)) == "CHIP_NOT_RECEIVED"
    assert (
        code_of(lambda: chips.receive(actor=user, maker=acme, allocation=allocation))
        == "CHIP_ALLOCATION_STATE"
    )
    chips.hand_over(actor=dscc, allocation=allocation)
    assert (
        code_of(lambda: chips.hand_over(actor=dscc, allocation=allocation))
        == "CHIP_ALLOCATION_STATE"
    )
    chips.receive(actor=user, maker=acme, allocation=allocation)
    allocation.refresh_from_db()
    assert allocation.status == AllocationStatus.RECEIVED and allocation.received_by == user


# ------------------------------------------------------------------ install


def test_a_valid_first_tap_installs_the_chip_on_its_chassis_number(
    dscc, admin, acme, user, three, stock
):
    allocation = received(dscc, user, acme, model_of(admin, acme))
    line = allocation.lines.order_by("chassis_no").first()
    done = install(user, acme, line)  # DSCC gave the number: none needs to be typed
    assert done.installed_at and done.installed_by == user and done.install_photo_id
    chip = Tag.objects.get(pk=line.tag_id)
    assert chip.status == TagStatus.INSTALLED and chip.bound_id is None
    assert TagEvent.objects.filter(tag=chip, type=EventType.INSTALL).exists()
    # a second install of the same chip is refused
    assert code_of(lambda: install(user, acme, line)) == "CHIP_ALREADY_INSTALLED"


def test_the_installer_cannot_change_the_number_dscc_gave(dscc, admin, acme, user, three, stock):
    allocation = received(dscc, user, acme, model_of(admin, acme))
    line = allocation.lines.first()
    assert (
        code_of(lambda: install(user, acme, line, chassis_no="OTHER-1"))
        == "CHIP_CHASSIS_NO_MISMATCH"
    )
    assert Tag.objects.get(pk=line.tag_id).status == TagStatus.ISSUED
    install(user, acme, line, chassis_no=line.chassis_no.lower())  # the same number, any case


def test_with_manufacturer_numbers_the_install_gives_the_number_once(
    dscc, admin, acme, user, three, stock
):
    set_setting(dscc, "CHASSIS_NUMBER_ASSIGNED_BY_DSCC", False)
    allocation = received(dscc, user, acme, model_of(admin, acme), quantity=2)
    first, second = list(allocation.lines.order_by("created_at"))
    assert code_of(lambda: install(user, acme, first)) == "CHIP_CHASSIS_NO_REQUIRED"
    done = install(user, acme, first, chassis_no="ab-123")
    assert done.chassis_no == "AB123"
    assert (
        code_of(lambda: install(user, acme, second, chassis_no="AB 123")) == "CHIP_CHASSIS_NO_TAKEN"
    )


def test_a_photo_of_the_plate_is_required_and_must_be_the_organisations_own(
    dscc, admin, acme, user, three, stock, django_user_model, grant
):
    allocation = received(dscc, user, acme, model_of(admin, acme))
    line = allocation.lines.first()
    assert code_of(lambda: install(user, acme, line, photo=False)) == "CHIP_PHOTO_REQUIRED"
    stranger = maker_user(django_user_model, grant, make_maker(admin, code="OTHR"))
    foreign = plate_photo(stranger)
    assert (
        code_of(
            lambda: chips.install(
                actor=user,
                maker=acme,
                url=simulator.tap(Tag.objects.get(pk=line.tag_id)),
                photo_id=foreign,
            )
        )
        == "PHOTO_FILE_INVALID"
    )


@pytest.mark.parametrize("bad", ["wrong_cmac", "tamper_open", "unknown_uid", "foreign_key"])
def test_a_chip_whose_first_tap_fails_is_not_installed(dscc, admin, acme, user, three, stock, bad):
    allocation = received(dscc, user, acme, model_of(admin, acme))
    line = allocation.lines.first()
    tag = Tag.objects.get(pk=line.tag_id)
    with pytest.raises(BusinessRuleError) as e:
        chips.install(
            actor=user, maker=acme, url=simulator.tap(tag, bad=bad), photo_id=plate_photo(user)
        )
    assert e.value.code in {"CHIP_INSTALL_CHECK_FAILED", "CHIP_NOT_FOUND"}
    line.refresh_from_db()
    assert line.installed_at is None


def test_a_tap_used_by_a_typing_mistake_asks_for_another_tap(dscc, admin, acme, user, three, stock):
    """X18 B-113: it said the chip had failed its check, as if the chip were broken."""
    line = received(dscc, user, acme, model_of(admin, acme)).lines.first()
    url = simulator.tap(Tag.objects.get(pk=line.tag_id))

    def with_url(chassis_no=""):
        return chips.install(
            actor=user, maker=acme, url=url, chassis_no=chassis_no, photo_id=plate_photo(user)
        )

    assert code_of(lambda: with_url("WRONG1")) == "CHIP_CHASSIS_NO_MISMATCH"
    assert code_of(with_url) == "CHIP_TAP_USED"
    assert install(user, acme, line).installed_at is not None  # a new tap goes through


def test_another_makers_chip_looks_like_a_chip_that_does_not_exist(
    dscc, admin, acme, user, three, stock, django_user_model, grant
):
    allocation = received(dscc, user, acme, model_of(admin, acme))
    line = allocation.lines.first()
    other = make_maker(admin, code="OTHR")
    stranger = maker_user(django_user_model, grant, other)
    assert code_of(lambda: install(stranger, other, line)) == "CHIP_NOT_FOUND"
    assert (
        code_of(lambda: chips.receive(actor=stranger, maker=other, allocation=allocation))
        == "CHIP_NOT_FOUND"
    )


# ------------------------------------------------------------------ the chassis that needs a chip


def test_a_chassis_is_entered_without_a_chip_until_dscc_requires_one(admin, acme, user, three):
    chassis = add(user, acme, "1")
    assert not chips.has_chip(chassis.pk)


def test_a_model_after_the_cut_over_date_cannot_enter_a_chassis_without_an_installed_chip(
    dscc, admin, acme, user, three, stock
):
    set_setting(dscc, "CHASSIS_NUMBER_ASSIGNED_BY_DSCC", False)
    set_setting(dscc, "CHASSIS_CHIP_REQUIRED_FROM", "2000-01-01")
    code = code_of(lambda: add(user, acme, "1"))
    assert code == "CHASSIS_CHIP_REQUIRED"
    assert not ChassisMaster.objects.exists()
    allocation = received(dscc, user, acme, model_of(admin, acme), quantity=1)
    install(user, acme, allocation.lines.get(), chassis_no="CH-1")
    chassis = add(user, acme, "1")  # CH-1 normalises to CH1: the number the chip was installed on
    chip = Tag.objects.get(allocation_line__allocation=allocation)
    assert (chip.bound_type, chip.bound_id, chip.status) == (
        BoundType.CHASSIS,
        chassis.pk,
        TagStatus.INSTALLED,
    )
    assert chips.has_chip(chassis.pk)
    assert code_of(lambda: add(user, acme, "2")) == "CHASSIS_CHIP_REQUIRED"


def test_the_requirement_does_not_reach_a_model_approved_before_the_date(
    dscc, admin, acme, user, three
):
    set_setting(
        dscc, "CHASSIS_CHIP_REQUIRED_FROM", (timezone.localdate() + timedelta(days=30)).isoformat()
    )
    assert add(user, acme, "1")
    set_setting(dscc, "CHASSIS_CHIP_REQUIRED", False)
    set_setting(dscc, "CHASSIS_CHIP_REQUIRED_FROM", "2000-01-01")
    assert add(user, acme, "2")


def test_a_chip_installed_after_the_chassis_exists_is_bound_at_once(
    dscc, admin, acme, user, three, stock
):
    chassis = add(user, acme, "1")
    set_setting(dscc, "CHASSIS_NUMBER_ASSIGNED_BY_DSCC", False)
    allocation = received(dscc, user, acme, model_of(admin, acme), quantity=1)
    install(user, acme, allocation.lines.get(), chassis_no=chassis.chassis_no)
    chip = Tag.objects.get(allocation_line__allocation=allocation)
    assert chip.bound_id == chassis.pk and chips.chassis_chip(chassis.pk) == chip


def test_a_chip_of_one_models_quota_is_not_installed_on_another_models_chassis(
    dscc, admin, acme, user, three, stock
):
    """Audit X13: a chip counted against the Rider quota cannot go on a Cruiser chassis."""
    model_with_quota(admin, acme, 3, name="Cruiser")
    chassis = add(user, acme, "9", model="Cruiser")
    set_setting(dscc, "CHASSIS_NUMBER_ASSIGNED_BY_DSCC", False)
    allocation = received(dscc, user, acme, model_of(admin, acme), quantity=1)
    line = allocation.lines.get()
    assert (
        code_of(lambda: install(user, acme, line, chassis_no=chassis.chassis_no))
        == "CHIP_MODEL_MISMATCH"
    )
    line.refresh_from_db()
    assert line.installed_at is None


# ------------------------------------------------------------------ replacement


def test_a_replacement_blocks_the_old_chip_and_issues_a_new_one(
    dscc, admin, acme, user, three, stock
):
    allocation = received(dscc, user, acme, model_of(admin, acme), quantity=1)
    line = allocation.lines.get()
    install(user, acme, line)
    old = Tag.objects.get(pk=line.tag_id)
    asked = chips.request_replacement(actor=user, maker=acme, line_id=line.pk, reason="cracked")
    assert (
        code_of(
            lambda: chips.request_replacement(
                actor=user, maker=acme, line_id=line.pk, reason="again"
            )
        )
        == "CHIP_REPLACEMENT_OPEN"
    )
    assert (
        code_of(
            lambda: chips.decide_replacement(actor=dscc, replacement=asked, approve=True, note="")
        )
        == "CHIP_REASON_REQUIRED"
    )
    done = chips.decide_replacement(actor=dscc, replacement=asked, approve=True, note="damage seen")
    assert done.status == ReplacementStatus.APPROVED and done.new_tag_id
    old.refresh_from_db()
    assert old.status == TagStatus.BLOCKED
    line.refresh_from_db()
    assert line.tag_id == done.new_tag_id and line.installed_at is None
    assert Tag.objects.get(pk=line.tag_id).status == TagStatus.ISSUED
    install(user, acme, line)  # the new one is installed in its turn
    assert (
        code_of(
            lambda: chips.decide_replacement(actor=dscc, replacement=asked, approve=False, note="x")
        )
        == "CHIP_REPLACEMENT_STATE"
    )


def test_a_chip_blocked_by_an_alarm_before_it_is_installed_can_be_replaced(
    dscc, admin, acme, user, three, stock
):
    """X18 B-114: approving failed on the state of the blocked chip; its number was stuck."""
    line = received(dscc, user, acme, model_of(admin, acme)).lines.first()
    old = Tag.objects.get(pk=line.tag_id)
    with pytest.raises(BusinessRuleError):
        chips.install(
            actor=user,
            maker=acme,
            url=simulator.tap(old, bad="wrong_cmac"),
            photo_id=plate_photo(user),
        )
    old.refresh_from_db()
    assert old.status == TagStatus.BLOCKED
    asked = chips.request_replacement(actor=user, maker=acme, line_id=line.pk, reason="blocked")
    chips.decide_replacement(actor=dscc, replacement=asked, approve=True, note="new chip")
    line.refresh_from_db()
    assert line.tag_id != old.pk
    assert install(user, acme, line).installed_at is not None


def test_a_rejected_replacement_changes_nothing(dscc, admin, acme, user, three, stock):
    allocation = received(dscc, user, acme, model_of(admin, acme), quantity=1)
    line = allocation.lines.get()
    install(user, acme, line)
    asked = chips.request_replacement(actor=user, maker=acme, line_id=line.pk, reason="lost")
    done = chips.decide_replacement(actor=dscc, replacement=asked, approve=False, note="it is fine")
    assert done.status == ReplacementStatus.REJECTED
    line.refresh_from_db()
    assert Tag.objects.get(pk=line.tag_id).status == TagStatus.INSTALLED and line.installed_at


def test_a_replacement_chip_takes_over_a_chassis_that_already_exists(
    dscc, admin, acme, user, three, stock
):
    set_setting(dscc, "CHASSIS_NUMBER_ASSIGNED_BY_DSCC", False)
    allocation = received(dscc, user, acme, model_of(admin, acme), quantity=1)
    line = allocation.lines.get()
    install(user, acme, line, chassis_no="CH-1")
    chassis = add(user, acme, "1")
    asked = chips.request_replacement(actor=user, maker=acme, line_id=line.pk, reason="damaged")
    done = chips.decide_replacement(actor=dscc, replacement=asked, approve=True, note="ok")
    install(user, acme, ChipAllocationLine.objects.get(pk=line.pk))
    assert done.new_tag_id is not None
    new = Tag.objects.get(pk=done.new_tag_id)
    assert new.bound_id == chassis.pk and chips.chassis_chip(chassis.pk) == new
    assert Tag.objects.get(pk=done.old_tag_id).status == TagStatus.BLOCKED


# ------------------------------------------------------------------ API


def api(u):
    c = APIClient()
    c.force_authenticate(u)
    return c


def test_the_officer_api_allocates_hands_over_and_serves_the_sheet(dscc, admin, acme, three, stock):
    model = model_of(admin, acme)
    c = api(dscc)
    body = {"manufacturer": str(acme.pk), "approved_model": str(model.pk), "quantity": 2}
    made = c.post("/api/v1/tags/allocations/", body, format="json")
    assert made.status_code == 201, made.content
    assert len(made.data["lines"]) == 2 and made.data["status"] == "PREPARED"
    listed = c.get("/api/v1/tags/allocations/")
    assert listed.status_code == 200 and listed.data["results"][0]["installed_count"] == 0
    assert "lines" not in listed.data["results"][0]
    pk = made.data["id"]
    assert (
        c.get(f"/api/v1/tags/allocations/{pk}/pdf/").data["url"].startswith("https://files.test/")
    )
    assert c.post(f"/api/v1/tags/allocations/{pk}/hand-over/").data["status"] == "HANDED_OVER"
    assert c.post(f"/api/v1/tags/allocations/{pk}/hand-over/").status_code == 422


def test_the_number_carries_the_whole_code_of_the_company(admin, acme, three):
    """X18 B-112: a code like DSCC-MFL-2026-00002 was cut to DSCCMFL202, the same for everyone."""
    acme.code = "DSCC-MFL-2026-00002"
    with transaction.atomic():
        number = chips.next_chassis_no(acme, model_of(admin, acme), year=2026)
    assert number.startswith("DSCCMFL202600002RIDER2026") and len(number) <= 50


def test_who_allocates_chips_can_pick_the_company_and_its_model(staff, admin, acme, three):
    """X18 B-111: the CRO opened the form and both lists stayed empty (403)."""
    model = model_of(admin, acme)
    cro = api(staff("tags.view", "tags.allocate"))
    makers = cro.get("/api/v1/fleet/manufacturers/")
    assert makers.status_code == 200 and str(acme.pk) in {m["id"] for m in makers.json()}
    models = cro.get("/api/v1/fleet/models/?status=APPROVED")
    assert models.status_code == 200 and str(model.pk) in {m["id"] for m in models.json()}
    # reading only, and only for those who pick
    assert cro.post("/api/v1/fleet/manufacturers/", {}, format="json").status_code == 403
    assert api(staff("tags.view")).get("/api/v1/fleet/manufacturers/").status_code == 403


def test_each_chip_endpoint_needs_its_permission(staff, dscc, admin, acme, user, three, stock):
    nobody = api(staff("tags.view", "tags.verify"))
    assert nobody.get("/api/v1/tags/allocations/").status_code == 403
    assert nobody.get("/api/v1/tags/replacements/").status_code == 403
    assert nobody.post("/api/v1/tags/allocations/", {}, format="json").status_code == 403
    assert nobody.get("/api/v1/tags/portal/allocations/").status_code == 403
    assert (
        api(user).get("/api/v1/tags/allocations/").status_code == 403
    )  # a manufacturer: not DSCC's list


def test_the_portal_shows_only_the_makers_own_handed_over_allocations(
    dscc, admin, acme, user, three, stock, django_user_model, grant
):
    model = model_of(admin, acme)
    prepared = chips.create_allocation(actor=dscc, maker=acme, model=model, quantity=1)
    c = api(user)
    assert c.get("/api/v1/tags/portal/allocations/").data["results"] == []  # DSCC's paperwork
    chips.hand_over(actor=dscc, allocation=prepared)
    rows = c.get("/api/v1/tags/portal/allocations/").data["results"]
    assert [r["allocation_no"] for r in rows] == [prepared.allocation_no]
    other = maker_user(django_user_model, grant, make_maker(admin, code="OTHR"))
    assert api(other).get("/api/v1/tags/portal/allocations/").data["results"] == []
    assert api(other).get(f"/api/v1/tags/portal/allocations/{prepared.pk}/").status_code == 404


def test_the_portal_receives_installs_and_asks_for_a_replacement(
    dscc, admin, acme, user, three, stock
):
    model = model_of(admin, acme)
    made = chips.create_allocation(actor=dscc, maker=acme, model=model, quantity=1)
    chips.hand_over(actor=dscc, allocation=made)
    c = api(user)
    base = "/api/v1/tags/portal/allocations/"
    assert c.post(f"{base}{made.pk}/receive/").data["status"] == "RECEIVED"
    line = made.lines.get()
    url = simulator.tap(Tag.objects.get(pk=line.tag_id))
    photo = str(plate_photo(user))
    done = c.post(f"{base}install/", {"url": url, "photo": photo}, format="json")
    assert done.status_code == 200, done.content
    assert done.data["installed_count"] == 1
    asked = c.post(
        f"{base}replacements/request/", {"line": str(line.pk), "reason": "cracked"}, format="json"
    )
    assert asked.status_code == 201 and asked.data["status"] == "REQUESTED"
    assert c.get(f"{base}replacements/").data[0]["reason"] == "cracked"
    d = api(dscc)
    assert (
        d.get("/api/v1/tags/replacements/?status=REQUESTED").data["results"][0]["id"]
        == asked.data["id"]
    )
    decided = d.post(
        f"/api/v1/tags/replacements/{asked.data['id']}/decide/",
        {"approve": True, "note": "seen"},
        format="json",
    )
    assert decided.status_code == 200 and decided.data["status"] == "APPROVED"


# ------------------------------------------------------------------ the development simulator


def test_the_simulator_endpoint_makes_chips_taps_and_installs(dscc, admin, acme, user, three):
    c = api(dscc)
    made = c.post("/api/v1/tags/simulator/", {"action": "batch", "quantity": 2}, format="json")
    assert made.status_code == 200 and len(made.data["tags"]) == 2
    chip = made.data["tags"][0]
    tapped = c.post("/api/v1/tags/simulator/", {"action": "tap", "tag": chip["id"]}, format="json")
    assert tapped.data["url"].startswith("http")
    chassis = add(user, acme, "1")
    bound = c.post(
        "/api/v1/tags/simulator/",
        {"action": "install", "tag": chip["id"], "chassis": str(chassis.pk)},
        format="json",
    )
    assert bound.status_code == 200
    assert chips.has_chip(chassis.pk)
    bad = c.post(
        "/api/v1/tags/simulator/",
        {"action": "tap", "tag": made.data["tags"][1]["id"], "bad": "nonsense"},
        format="json",
    )
    assert bad.status_code == 422


def test_the_simulator_endpoint_is_refused_unless_the_simulator_is_on(dscc, settings):
    settings.TAG_SIMULATOR_ENABLED = False
    got = api(dscc).post("/api/v1/tags/simulator/", {"action": "batch"}, format="json")
    assert got.status_code == 422 and got.json()["code"] == "TAG_SIMULATOR_OFF"


def test_the_simulator_endpoint_needs_the_batch_permission(staff):
    nobody = api(staff("tags.view", "tags.verify", "tags.allocate"))
    assert (
        nobody.post("/api/v1/tags/simulator/", {"action": "batch"}, format="json").status_code
        == 403
    )


# ------------------------------------------------------------------ every way a chassis enters


def test_a_chip_is_tied_and_required_whichever_way_the_chassis_enters(
    dscc, admin, acme, user, three, stock
):
    """The review of X13.2: the form is only one door. ``create_chassis`` is the one place."""
    from apps.fleet import chassis_services

    set_setting(dscc, "CHASSIS_NUMBER_ASSIGNED_BY_DSCC", False)
    allocation = received(dscc, user, acme, model_of(admin, acme), quantity=1)
    install(user, acme, allocation.lines.get(), chassis_no="IMP-1")
    model = model_of(admin, acme)
    entered = chassis_services.create_chassis(
        actor=user,
        manufacturer_id=acme.pk,
        chassis_no="IMP-1",
        motor_no="MOT-IMP-1",
        approved_model=model,
        seat_capacity=4,
    )
    chip = Tag.objects.get(allocation_line__allocation=allocation)
    assert chip.bound_id == entered.pk  # tied by the generic door, not only the form
    set_setting(dscc, "CHASSIS_CHIP_REQUIRED_FROM", "2000-01-01")
    refused = code_of(
        lambda: chassis_services.create_chassis(
            actor=user,
            manufacturer_id=acme.pk,
            chassis_no="IMP-2",
            motor_no="MOT-IMP-2",
            approved_model=model,
            seat_capacity=4,
        )
    )
    assert refused == "CHASSIS_CHIP_REQUIRED"


def test_a_number_dscc_gave_to_one_maker_cannot_be_entered_by_another(
    dscc, admin, acme, user, three, stock
):
    from apps.fleet import chassis_services

    allocation = chips.create_allocation(
        actor=dscc, maker=acme, model=model_of(admin, acme), quantity=1
    )
    number = allocation.lines.get().chassis_no
    other = make_maker(admin, "OTH")
    assert (
        code_of(
            lambda: chassis_services.create_chassis(
                actor=dscc,
                manufacturer_id=other.pk,
                chassis_no=number,
                motor_no="MOT-OTHER-1",
                seat_capacity=4,
            )
        )
        == "CHIP_CHASSIS_NO_TAKEN"
    )


def test_every_write_of_the_chip_flow_is_audited(dscc, admin, acme, user, three, stock):
    from apps.core.models import AuditLog

    allocation = received(dscc, user, acme, model_of(admin, acme), quantity=1)
    line = install(user, acme, allocation.lines.get())
    request = chips.request_replacement(actor=user, maker=acme, line_id=line.pk, reason="broken")
    chips.decide_replacement(actor=dscc, replacement=request, approve=True, note="ok")
    seen = set(
        AuditLog.objects.filter(
            entity__in=["tags.allocation", "tags.allocation_line", "tags.replacement"]
        ).values_list("entity", flat=True)
    )
    assert seen == {"tags.allocation", "tags.allocation_line", "tags.replacement"}
    assert AuditLog.objects.filter(entity="tags.allocation").count() >= 3  # create, hand over, sign


def test_the_install_photo_must_be_a_picture(dscc, admin, acme, user, three, stock):
    from apps.core.models import File

    allocation = received(dscc, user, acme, model_of(admin, acme))
    line = allocation.lines.first()
    photo = plate_photo(user)
    File.objects.filter(pk=photo).update(mime_type="application/pdf")
    assert (
        code_of(
            lambda: chips.install(
                actor=user,
                maker=acme,
                url=simulator.tap(Tag.objects.get(pk=line.tag_id)),
                photo_id=photo,
            )
        )
        == "PHOTO_FILE_INVALID"
    )


@pytest.mark.django_db(transaction=True)
def test_two_allocations_at_once_never_exceed_the_quota_or_share_a_chip(
    dscc, admin, acme, three, stock
):
    """The licence row is locked first and stock is taken with SKIP LOCKED: of two simultaneous
    requests for the whole quota (3), exactly one is served and no chip is allocated twice."""
    import threading

    from django.db import connection

    model = model_of(admin, acme)  # quota 3
    outcomes: list[str] = []
    barrier = threading.Barrier(2)

    def work() -> None:
        try:
            barrier.wait(timeout=10)
            chips.create_allocation(actor=dscc, maker=acme, model=model, quantity=3)
            outcomes.append("ok")
        except (BusinessRuleError, ConflictError) as exc:
            outcomes.append(exc.code)
        finally:
            connection.close()

    threads = [threading.Thread(target=work) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    assert outcomes.count("ok") == 1 and "CHIP_ALLOCATION_OVER_QUOTA" in outcomes
    assert ChipAllocationLine.objects.count() == 3
    assert ChipAllocationLine.objects.values("tag").distinct().count() == 3
