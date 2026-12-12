"""X13.1: the tags API: permissions, batches, tags, events and the check of a tap."""

import json
import uuid

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.tags import keys, services, simulator, supplier
from apps.tags.enums import BoundType, TagKind, TagStatus
from apps.tags.models import Tag, TagEvent

pytestmark = pytest.mark.django_db
BASE = "/api/v1/tags/"


def api(user):
    c = APIClient()
    c.force_authenticate(user)
    return c


@pytest.fixture
def admin(staff):
    return api(staff("tags.view", "tags.manage_batches", "tags.block", "tags.verify"))


def batch_body(**kw):
    return {
        "kind": "CHASSIS_CHIP",
        "supplier": keys.TEST_SUPPLIER,
        "key_id": keys.TEST_KEY_ID,
        "quantity": 2,
        **kw,
    }


# ------------------------------------------------------------------ who may do what


def test_each_endpoint_needs_its_own_permission(staff, actor, chips):
    chip = chips[0]
    url = simulator.tap(chip)
    cases = [
        ("get", "batches/", None, "tags.view"),
        ("get", "tags/", None, "tags.view"),
        ("get", "events/", None, "tags.view"),
        ("get", "options/", None, "tags.view"),
        ("post", "batches/", batch_body(), "tags.manage_batches"),
        ("post", f"tags/{chip.pk}/block/", {"reason": "x"}, "tags.block"),
        ("post", f"tags/{chip.pk}/unblock/", {"reason": "x"}, "tags.block"),
        ("post", "verify/nfc/", {"url": url}, "tags.verify"),
        ("post", "verify/uhf/", {"epc": "3034"}, "tags.verify"),
    ]
    everything = ("tags.view", "tags.manage_batches", "tags.block", "tags.verify")
    for method, path, body, code in cases:
        without = api(staff(*(c for c in everything if c != code)))
        assert getattr(without, method)(BASE + path, body, format="json").status_code == 403, (
            path,
            code,
        )
        nobody = api(staff())
        assert getattr(nobody, method)(BASE + path, body, format="json").status_code == 403
    assert APIClient().get(BASE + "batches/").status_code in (401, 403)


def test_a_citizen_has_no_access_at_all(django_user_model):
    citizen = django_user_model.objects.create_user(
        "c@example.com", "pw-12345-test", user_type="CITIZEN"
    )
    for path in ("batches/", "tags/", "events/", "options/"):
        assert api(citizen).get(BASE + path).status_code == 403
    assert api(citizen).post(BASE + "verify/nfc/", {"url": "x"}, format="json").status_code == 403


def test_the_view_permission_does_not_allow_a_write(staff):
    viewer = api(staff("tags.view"))
    assert viewer.post(BASE + "batches/", batch_body(), format="json").status_code == 403


# ------------------------------------------------------------------ batches


def test_a_batch_goes_from_order_to_received_through_the_api(admin):
    created = admin.post(BASE + "batches/", batch_body(), format="json")
    assert created.status_code == 201 and created.json()["status"] == "ORDERED"
    bid = created.json()["id"]
    sent = admin.post(f"{BASE}batches/{bid}/export/")
    assert sent.status_code == 200 and "attachment" in sent["Content-Disposition"]
    opened = supplier.open_encoding_file(sent.content, keys.TEST_SUPPLIER)
    manifest = supplier.sign_manifest(
        keys.TEST_SUPPLIER,
        {
            "batch": opened["batch"],
            "kind": "CHASSIS_CHIP",
            "tags": [{"uid": "04AABBCCDD1001"}, {"uid": "04AABBCCDD1002"}],
        },
    )
    upload = SimpleUploadedFile("manifest.json", manifest, content_type="application/json")
    got = admin.post(f"{BASE}batches/{bid}/import-manifest/", {"file": upload}, format="multipart")
    assert got.status_code == 200
    body = got.json()
    assert (body["status"], body["created"], body["already"], body["tag_count"]) == (
        "RECEIVED",
        2,
        False,
        2,
    )
    closed = admin.post(f"{BASE}batches/{bid}/close/")
    assert closed.json()["status"] == "CLOSED"
    listed = admin.get(BASE + "batches/", {"status": "CLOSED", "q": opened["batch"]}).json()
    assert listed["count"] == 1 and listed["results"][0]["personalised_count"] == 2


def test_a_bad_batch_body_and_a_wrong_state_are_refused(admin, actor):
    assert admin.post(BASE + "batches/", batch_body(quantity=0), format="json").status_code == 400
    assert admin.post(BASE + "batches/", batch_body(kind="WHEEL"), format="json").status_code == 400
    wrong_key = admin.post(BASE + "batches/", batch_body(key_id="NOPE"), format="json")
    assert wrong_key.status_code == 422 and wrong_key.json()["code"] == "TAG_KEY_UNKNOWN"
    batch = services.create_batch(
        actor=actor,
        kind=TagKind.CHASSIS_CHIP,
        supplier=keys.TEST_SUPPLIER,
        key_id=keys.TEST_KEY_ID,
        quantity=1,
    )
    state = admin.post(f"{BASE}batches/{batch.pk}/close/")
    assert state.status_code == 422 and state.json()["code"] == "TAG_BATCH_STATE"
    no_file = admin.post(f"{BASE}batches/{batch.pk}/import-manifest/", {}, format="multipart")
    assert no_file.status_code == 400
    assert admin.get(f"{BASE}batches/{uuid.uuid4()}/").status_code == 404


def test_options_name_the_keys_and_never_show_one(admin):
    body = admin.get(BASE + "options/").json()
    assert body["key_ids"] == ["TEST-1"] and body["suppliers"] == ["TEST-SUPPLIER"]
    assert body["simulator"] is True and body["keys_configured"] is True
    store = keys.get_store().keyset(keys.TEST_KEY_ID)
    assert store.meta.hex() not in json.dumps(body) and store.file.hex() not in json.dumps(body)


# ------------------------------------------------------------------ tags and events


def test_tags_are_found_by_uid_epc_batch_and_what_they_are_bound_to(admin, actor, chips):
    plate_batch = simulator.make_batch(actor=actor, kind=TagKind.PLATE_UHF, quantity=1)
    plate = plate_batch.tags.get()
    chassis = uuid.uuid4()
    services.bind(actor=actor, tag=chips[0], bound_type=BoundType.CHASSIS, bound_id=chassis)

    def ids(**params):
        return {r["id"] for r in admin.get(BASE + "tags/", params).json()["results"]}

    # 11 characters: a search of 10, 13 or 17 digits is refused as a NID search (rule 2), and a
    # random hex UID can by chance be all digits
    prefix = chips[1].uid[:11]
    assert ids(q=prefix) == {str(chips[1].pk)} | {
        str(t.pk) for t in chips if t.uid.startswith(prefix)
    }
    assert ids(q=str(chassis)) == {str(chips[0].pk)}
    assert ids(q=plate.epc) == {str(plate.pk)}
    assert ids(kind="PLATE_UHF") == {str(plate.pk)}
    assert ids(status="INSTALLED") == {str(chips[0].pk)}
    assert ids(bound="yes") == {str(chips[0].pk)} and ids(bound="no") == {
        str(t.pk) for t in (*chips[1:], plate)
    }
    assert ids(batch=str(plate_batch.pk)) == {str(plate.pk)}
    assert ids(batch="not-a-uuid") == set()
    one = admin.get(f"{BASE}tags/{chips[0].pk}/").json()
    assert (
        one["bound_id"] == str(chassis)
        and one["simulated"] is True
        and "key" not in json.dumps(one).lower()
    )


def test_block_and_unblock_with_a_reason(admin, chips):
    chip = chips[0]
    assert admin.post(f"{BASE}tags/{chip.pk}/block/", {}, format="json").status_code == 400
    blocked = admin.post(
        f"{BASE}tags/{chip.pk}/block/", {"reason": "reported stolen"}, format="json"
    )
    assert blocked.status_code == 200 and blocked.json()["status"] == "BLOCKED"
    again = admin.post(f"{BASE}tags/{chip.pk}/block/", {"reason": "x"}, format="json")
    assert again.status_code == 422 and again.json()["code"] == "TAG_STATE"
    freed = admin.post(f"{BASE}tags/{chip.pk}/unblock/", {"reason": "found"}, format="json")
    assert freed.json()["status"] == TagStatus.PERSONALISED


def test_events_list_with_filters_and_the_actor_name(admin, chips, actor):
    from apps.tags import verification

    verification.verify_nfc(simulator.tap(chips[0]), actor=actor, place="desk")
    verification.verify_nfc(simulator.tap(chips[0], bad="wrong_cmac"), actor=actor)
    rows = admin.get(BASE + "events/", {"tag": str(chips[0].pk), "failed": "1"}).json()["results"]
    assert [r["reason"] for r in rows] == ["CLONE_BAD_CMAC"] and rows[0]["actor_name"]
    ok = admin.get(BASE + "events/", {"type": "VERIFY_OK"}).json()["results"]
    assert len(ok) == 1 and ok[0]["place"] == "desk" and ok[0]["counter"] == 0
    assert admin.get(BASE + "events/", {"tag": "nope"}).json()["count"] == 0
    assert admin.get(BASE + "events/", {"q": "BAD_CMAC"}).json()["count"] >= 1


# ------------------------------------------------------------------ checking a tap


def test_a_tap_is_checked_through_the_api_and_the_check_is_recorded(admin, chips):
    chassis = uuid.uuid4()
    services.bind(actor=None, tag=chips[0], bound_type=BoundType.CHASSIS, bound_id=chassis)
    url = simulator.tap(chips[0])
    ok = admin.post(
        BASE + "verify/nfc/",
        {"url": url, "chassis_id": str(chassis), "place": "fitness"},
        format="json",
    )
    assert ok.status_code == 200
    body = ok.json()
    assert (body["outcome"], body["match"], body["authentic"], body["tamper"]) == (
        "PASS",
        "MATCH",
        True,
        "CLOSED",
    )
    assert TagEvent.objects.get(id=body["event_id"]).place == "fitness"
    replay = admin.post(BASE + "verify/nfc/", {"url": url}, format="json").json()
    assert (replay["outcome"], replay["reason"]) == ("FAIL", "REPLAY")  # an officer sees the reason
    wrong = admin.post(
        BASE + "verify/nfc/",
        {"url": simulator.tap(chips[0]), "chassis_id": str(uuid.uuid4())},
        format="json",
    )
    assert wrong.json()["reason"] == "CONTEXT_MISMATCH"


def test_a_malformed_check_is_a_failed_check_not_an_error(admin):
    body = admin.post(
        BASE + "verify/nfc/", {"url": "https://x.example/other"}, format="json"
    ).json()
    assert (body["outcome"], body["reason"]) == ("FAIL", "MALFORMED")
    assert admin.post(BASE + "verify/nfc/", {}, format="json").status_code == 400
    assert (
        admin.post(
            BASE + "verify/nfc/", {"url": "x", "chassis_id": "no"}, format="json"
        ).status_code
        == 400
    )


def test_a_nfc_url_in_a_query_string_is_not_a_way_in(admin):
    before = TagEvent.objects.count()
    assert (
        admin.get(BASE + "verify/nfc/", {"url": "x"}).status_code == 403
    )  # only a POST body is read
    assert TagEvent.objects.count() == before


def test_a_uhf_read_is_checked_through_the_api(admin, actor):
    plate = simulator.make_batch(actor=actor, kind=TagKind.PLATE_UHF, quantity=1).tags.get()
    read = simulator.read(plate)
    body = {
        "tid": read.tid,
        "epc": read.epc,
        "challenge": (read.challenge or b"").hex(),
        "response": (read.response or b"").hex(),
        "reader": "R-1",
    }
    ok = admin.post(BASE + "verify/uhf/", body, format="json").json()
    assert (ok["outcome"], ok["authentic"]) == ("PASS", True)
    identified = admin.post(BASE + "verify/uhf/", {"epc": plate.epc}, format="json").json()
    assert (identified["outcome"], identified["reason"]) == ("IDENTIFIED", "UNAUTHENTICATED")
    assert admin.post(BASE + "verify/uhf/", {"challenge": "zz"}, format="json").status_code == 400
    assert Tag.objects.get(pk=plate.pk).status == TagStatus.PERSONALISED


def test_every_role_that_works_in_a_tags_tab_can_open_the_tags_page():
    """Audit X13: the page opens on ``tags.view`` and the CRO (allocations), the collection desk
    (plates) and the police administrator (readers) held the tab's right but not that one, so
    none of them could reach the page."""
    from apps.iam.registry import DEFAULT_ROLES

    needs = {"tags.allocate", "tags.plate_desk", "tags.manage_readers"}
    for role in DEFAULT_ROLES:
        perms = set(role.permissions)
        if perms & needs:
            assert "tags.view" in perms, role.code
