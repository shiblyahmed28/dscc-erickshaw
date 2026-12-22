"""X13.1: the encoding file for the supplier and the supplier's signed manifest."""

import json

import pytest

from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import AuditLog
from apps.tags import keys, services, supplier
from apps.tags.enums import BatchStatus, EventType, TagKind, TagStatus
from apps.tags.models import Tag, TagEvent

pytestmark = pytest.mark.django_db
HOST = "https://officer.example"


def code_of(call):
    with pytest.raises(BusinessRuleError) as exc:
        call()
    return exc.value.code


def order(actor, kind=TagKind.CHASSIS_CHIP, quantity=3, **kw):
    return services.create_batch(
        actor=actor,
        kind=kind,
        supplier=keys.TEST_SUPPLIER,
        key_id=keys.TEST_KEY_ID,
        quantity=quantity,
        **kw,
    )


def manifest(of, uids, **changes):
    body = {"batch": of.batch_no, "kind": of.kind, "tags": [{"uid": u} for u in uids]}
    body.update(changes)
    return supplier.sign_manifest(of.supplier, body)


UIDS = ["04AABBCCDD0001", "04AABBCCDD0002", "04AABBCCDD0003"]


def test_the_encoding_file_is_for_the_supplier_only_and_holds_no_key(actor):
    batch = order(actor)
    data = services.export_batch(actor=actor, batch=batch, host=HOST)
    opened = supplier.open_encoding_file(data, keys.TEST_SUPPLIER)
    assert opened["batch"] == batch.batch_no and opened["kind"] == "CHASSIS_CHIP"
    assert opened["quantity"] == 3 and opened["key_id"] == keys.TEST_KEY_ID
    assert opened["template"] == f"{HOST}/t/chassis?k=TEST-1&p={{PICC}}&s={{TT}}&m={{MAC}}"
    assert opened["diversification"]["algorithm"] == "AN10922-AES128-CMAC"
    store = keys.get_store().keyset(keys.TEST_KEY_ID)
    raw = data.decode() + json.dumps(opened)
    assert store.uhf is not None
    for secret in (store.meta.hex(), store.file.hex(), store.uhf.hex()):
        assert secret not in raw
    assert (
        "CHASSIS_CHIP" not in data.decode()
    )  # what the file says is not readable without the secret
    batch.refresh_from_db()
    assert batch.status == BatchStatus.ENCODED and batch.export_file_id and batch.exported_at


def test_two_exports_of_one_batch_differ_but_both_open(actor):
    batch = order(actor)
    one = services.export_batch(actor=actor, batch=batch, host=HOST)
    two = services.export_batch(actor=actor, batch=batch, host=HOST)
    assert one != two
    assert supplier.open_encoding_file(two, keys.TEST_SUPPLIER)["batch"] == batch.batch_no


def test_a_changed_encoding_file_does_not_open(actor):
    data = json.loads(services.export_batch(actor=actor, batch=order(actor), host=HOST))
    data["batch"] = "TB-2026-9999"  # the header is authenticated too
    assert code_of(
        lambda: supplier.open_encoding_file(json.dumps(data).encode(), keys.TEST_SUPPLIER)
    ) == ("TAG_ENCODING_FILE_INVALID")
    assert code_of(lambda: supplier.open_encoding_file(b"nonsense", keys.TEST_SUPPLIER)) == (
        "TAG_ENCODING_FILE_INVALID"
    )


def test_a_uhf_batch_has_no_url_template(actor):
    batch = order(actor, kind=TagKind.PLATE_UHF)
    data = supplier.open_encoding_file(
        services.export_batch(actor=actor, batch=batch, host=HOST), keys.TEST_SUPPLIER
    )
    assert data["template"] is None and data["diversification"]["system_id_hex"]


def test_a_signed_manifest_registers_the_chips(actor):
    batch = order(actor)
    services.export_batch(actor=actor, batch=batch, host=HOST)
    result = services.import_manifest(actor=actor, batch=batch, data=manifest(batch, UIDS))
    assert (result.created, result.personalised, result.already) == (3, 0, False)
    batch.refresh_from_db()
    assert batch.status == BatchStatus.RECEIVED and batch.received_at and batch.manifest_sha256
    assert set(batch.tags.values_list("status", flat=True)) == {TagStatus.PERSONALISED}
    assert TagEvent.objects.filter(type=EventType.PERSONALISE).count() == 3
    actions = set(AuditLog.objects.filter(entity="tags.batch").values_list("action", flat=True))
    assert {AuditAction.CREATE, AuditAction.EXPORT, AuditAction.IMPORT} <= actions


def test_importing_the_same_manifest_again_changes_nothing(actor):
    batch = order(actor)
    services.export_batch(actor=actor, batch=batch, host=HOST)
    data = manifest(batch, UIDS)
    services.import_manifest(actor=actor, batch=batch, data=data)
    events = TagEvent.objects.count()
    again = services.import_manifest(actor=actor, batch=batch, data=data)
    assert again.already and (again.created, again.personalised) == (0, 0)
    assert TagEvent.objects.count() == events and Tag.objects.count() == 3
    # a different manifest for a batch already received is refused
    other = manifest(batch, [u[:-1] + "9" for u in UIDS])
    assert (
        code_of(lambda: services.import_manifest(actor=actor, batch=batch, data=other))
        == "TAG_BATCH_STATE"
    )


def test_a_manifest_cannot_be_imported_before_the_file_was_sent(actor):
    batch = order(actor)
    assert code_of(
        lambda: services.import_manifest(actor=actor, batch=batch, data=manifest(batch, UIDS))
    ) == ("TAG_BATCH_STATE")


@pytest.mark.parametrize(
    ("make", "code"),
    [
        (lambda b: manifest(b, UIDS)[:-3], "TAG_MANIFEST_INVALID"),  # cut short
        (lambda b: b"[]", "TAG_MANIFEST_INVALID"),
        (
            lambda b: json.dumps({**json.loads(manifest(b, UIDS)), "format": "x"}).encode(),
            "TAG_MANIFEST_INVALID",
        ),
        (lambda b: manifest(b, UIDS, batch="TB-2026-9999"), "TAG_MANIFEST_MISMATCH"),
        (lambda b: manifest(b, UIDS, kind="PLATE_NFC"), "TAG_MANIFEST_MISMATCH"),
        (lambda b: manifest(b, UIDS[:2]), "TAG_MANIFEST_MISMATCH"),  # a chip short
        (lambda b: manifest(b, [UIDS[0], UIDS[0], UIDS[1]]), "TAG_MANIFEST_DUPLICATE"),
        (lambda b: manifest(b, [UIDS[0], UIDS[1], "04ZZ"]), "TAG_UID_INVALID"),
    ],
)
def test_a_bad_manifest_is_refused_and_registers_nothing(actor, make, code):
    batch = order(actor)
    services.export_batch(actor=actor, batch=batch, host=HOST)
    assert (
        code_of(lambda: services.import_manifest(actor=actor, batch=batch, data=make(batch)))
        == code
    )
    batch.refresh_from_db()
    assert batch.status == BatchStatus.ENCODED and not Tag.objects.exists()


def test_a_manifest_changed_after_signing_is_refused(actor):
    batch = order(actor)
    services.export_batch(actor=actor, batch=batch, host=HOST)
    body = json.loads(manifest(batch, UIDS))
    body["tags"][0]["uid"] = "04FFFFFFFF0001"  # swapped by someone on the way
    assert code_of(
        lambda: services.import_manifest(actor=actor, batch=batch, data=json.dumps(body).encode())
    ) == ("TAG_MANIFEST_INVALID")


def test_a_manifest_signed_for_another_supplier_is_refused(actor, settings, tmp_path):
    path = tmp_path / "k.json"
    path.write_text(json.dumps({"suppliers": {"OTHER": "77" * 32}}), encoding="utf-8")
    settings.TAG_KEYS_FILE = str(path)
    keys.reset_cache()
    batch = order(actor)
    services.export_batch(actor=actor, batch=batch, host=HOST)
    forged = supplier.sign_manifest(
        "OTHER", {"batch": batch.batch_no, "kind": batch.kind, "tags": []}
    )
    assert (
        code_of(lambda: services.import_manifest(actor=actor, batch=batch, data=forged))
        == "TAG_MANIFEST_MISMATCH"
    )


def test_a_uid_already_in_another_batch_is_refused(actor):
    first = order(actor, quantity=1)
    services.export_batch(actor=actor, batch=first, host=HOST)
    services.import_manifest(actor=actor, batch=first, data=manifest(first, UIDS[:1]))
    second = order(actor, quantity=1)
    services.export_batch(actor=actor, batch=second, host=HOST)
    with pytest.raises(ConflictError):
        services.import_manifest(actor=actor, batch=second, data=manifest(second, UIDS[:1]))
    second.refresh_from_db()
    assert second.status == BatchStatus.ENCODED


def test_chips_known_before_encoding_become_personalised_by_the_manifest(actor):
    batch = order(actor, uids=UIDS)
    assert set(batch.tags.values_list("status", flat=True)) == {TagStatus.BLANK}
    data = supplier.open_encoding_file(
        services.export_batch(actor=actor, batch=batch, host=HOST), keys.TEST_SUPPLIER
    )
    assert data["uids"] == sorted(UIDS)
    # a manifest that names other chips than the ones DSCC registered is refused
    wrong = manifest(batch, [*UIDS[:2], "04AABBCCDD0009"])
    assert (
        code_of(lambda: services.import_manifest(actor=actor, batch=batch, data=wrong))
        == "TAG_MANIFEST_MISMATCH"
    )
    result = services.import_manifest(actor=actor, batch=batch, data=manifest(batch, UIDS))
    assert (result.created, result.personalised) == (0, 3)
    assert set(batch.tags.values_list("status", flat=True)) == {TagStatus.PERSONALISED}


def test_a_uhf_manifest_names_the_tid_and_the_epc(actor):
    batch = order(actor, kind=TagKind.PLATE_UHF, quantity=1)
    services.export_batch(actor=actor, batch=batch, host=HOST)
    data = supplier.sign_manifest(
        batch.supplier,
        {
            "batch": batch.batch_no,
            "kind": batch.kind,
            "tags": [{"tid": "e2801105200070a4b3c2d1f0", "epc": "3034abcd"}],
        },
    )
    services.import_manifest(actor=actor, batch=batch, data=data)
    tag = batch.tags.get()
    assert (tag.uid, tag.epc) == ("E2801105200070A4B3C2D1F0", "3034ABCD")


def test_a_batch_can_be_closed_once_received(actor):
    batch = order(actor)
    assert code_of(lambda: services.close_batch(actor=actor, batch=batch)) == "TAG_BATCH_STATE"
    services.export_batch(actor=actor, batch=batch, host=HOST)
    services.import_manifest(actor=actor, batch=batch, data=manifest(batch, UIDS))
    assert services.close_batch(actor=actor, batch=batch).status == BatchStatus.CLOSED
    assert (
        code_of(lambda: services.export_batch(actor=actor, batch=batch, host=HOST))
        == "TAG_BATCH_STATE"
    )


def test_a_manifest_signature_with_non_ascii_text_is_refused_not_a_crash(actor):
    """X13.1 review: ``compare_digest`` raises on non-ASCII text; it must be a clean refusal."""
    batch = order(actor)
    signed = json.loads(manifest(batch, UIDS))
    signed["hmac"] = "é" * 64
    with pytest.raises(BusinessRuleError) as exc:
        supplier.read_manifest(batch, json.dumps(signed).encode())
    assert exc.value.code == "TAG_MANIFEST_INVALID"


# --- X18 G-012: an object of a rolled-back transaction is deleted ---


def _track_objects(monkeypatch):
    from apps.core import storage

    put: list[str] = []
    gone: list[str] = []
    real_put = storage.put_object

    def tracked_put(key, *args, **kwargs):
        put.append(key)
        real_put(key, *args, **kwargs)

    def tracked_delete(key):
        gone.append(key)

    monkeypatch.setattr(storage, "put_object", tracked_put)
    monkeypatch.setattr(storage, "delete_object", tracked_delete)
    return put, gone


def test_a_failed_import_leaves_no_object_behind(actor, monkeypatch):
    batch = order(actor)
    services.export_batch(actor=actor, batch=batch, host=HOST)
    put, gone = _track_objects(monkeypatch)

    def boom(**kwargs):
        raise RuntimeError("the chip event could not be written")

    monkeypatch.setattr(services, "record_event", boom)
    with pytest.raises(RuntimeError):
        services.import_manifest(actor=actor, batch=batch, data=manifest(batch, UIDS))
    assert len(put) == 1
    assert gone == put  # the object of the rolled-back file row was removed
    batch.refresh_from_db()
    assert batch.status == BatchStatus.ENCODED


def test_a_failed_export_leaves_no_object_behind(actor, monkeypatch):
    batch = order(actor)
    put, gone = _track_objects(monkeypatch)

    def boom(**kwargs):
        raise RuntimeError("the audit row could not be written")

    monkeypatch.setattr(services.audit, "record", boom)
    with pytest.raises(RuntimeError):
        services.export_batch(actor=actor, batch=batch, host=HOST)
    assert len(put) == 1
    assert gone == put
