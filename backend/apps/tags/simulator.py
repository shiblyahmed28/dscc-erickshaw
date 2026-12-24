"""The tag simulator (X13.1): fake chips with the test keys, for development, tests and the demo.

It does what a supplier and a chip do, through the same code paths DSCC uses with real chips: the
batch is ordered, the encoding file is made, a signed manifest comes back and is imported; a
"tap" is
the URL a personalised NTAG 424 DNA would mirror (next counter, correct MAC), and a "bad tap" is one
of the things that must be refused (wrong MAC, replay, counter backwards, tamper open, unknown
chip).

It is **refused unless ``TAG_SIMULATOR_ENABLED`` is on** (development and the demonstration VM; hard
rule 18), and the tags it makes are marked ``simulated``: a production install that somehow held one
refuses it at verification (``Reason.SIMULATED_REFUSED``).
"""

import hashlib
import json
import os
from datetime import datetime
from typing import Any

from django.utils import timezone

from apps.core import settings_store
from apps.core.exceptions import BusinessRuleError

from . import crypto, keys, services, supplier
from .enums import NFC_KINDS, TagKind
from .models import Tag, TagBatch
from .verification import UhfRead

BAD_TAPS = (
    "wrong_cmac",
    "replay",
    "backwards",
    "tamper_open",
    "jump",
    "unknown_uid",
    "foreign_key",
)
BAD_READS = ("wrong_answer", "no_tam", "replay", "unknown")
_PATH = {TagKind.CHASSIS_CHIP: "chassis", TagKind.PLATE_NFC: "plate"}


def require_enabled() -> None:
    if not keys.simulator_enabled():
        raise BusinessRuleError.from_code("TAG_SIMULATOR_OFF")


def _foreign_key(ours: bytes, uid: bytes, counter: int) -> bytes:
    """A key that is not ours and whose blocks never look like ours by chance: with one fixed key,
    1 tap in 64 did (the "PICCData" shape fixes only six bits)."""
    for value in range(0x99, 0x100):
        key = bytes([value]) * 16
        try:
            crypto.decrypt_picc(
                ours, crypto.encrypt_picc(key, uid, counter, _padding(uid, counter))
            )
        except crypto.TagCryptoError:
            return key
    raise AssertionError("no foreign key found")


def _padding(uid: bytes, counter: int) -> bytes:
    return hashlib.sha256(uid + counter.to_bytes(4, "little")).digest()[:5]


def _new_id(kind: str) -> str:
    if kind in NFC_KINDS:
        return ("04" + os.urandom(6).hex()).upper()  # 7 bytes, NXP's manufacturer byte first
    return ("E2" + os.urandom(11).hex()).upper()  # a 12-byte TID, class id E2 (ISO/IEC 15963)


def make_batch(
    *, actor: Any, kind: str, quantity: int, supplier_id: str = keys.TEST_SUPPLIER
) -> TagBatch:
    """A received batch of ``quantity`` personalised simulated tags, made through the real flow."""
    require_enabled()
    batch = services.create_batch(
        actor=actor,
        kind=kind,
        supplier=supplier_id,
        key_id=keys.TEST_KEY_ID,
        quantity=quantity,
        note="simulated",
        simulated=True,
    )
    services.export_batch(actor=actor, batch=batch, host=supplier.host())
    rows = []
    for _ in range(quantity):
        ident = _new_id(kind)
        rows.append(
            {"uid": ident} if kind in NFC_KINDS else {"tid": ident, "epc": "3034" + ident[-20:]}
        )
    manifest = supplier.sign_manifest(
        supplier_id, {"batch": batch.batch_no, "kind": kind, "tags": rows}
    )
    return services.import_manifest(actor=actor, batch=batch, data=manifest).batch


# ------------------------------------------------------------------ NFC


def _url(tag_kind: str, key_id: str, picc: bytes, letters: str, mac: bytes) -> str:
    return (
        f"{supplier.host()}/t/{_PATH[TagKind(tag_kind)]}?k={key_id}&p={picc.hex().upper()}"
        f"&s={letters}&m={mac.hex().upper()}"
    )


def tap(tag: Tag, *, bad: str | None = None) -> str:
    """The URL the chip mirrors on its next tap. A good tap advances the chip's own counter."""
    require_enabled()
    if bad not in (None, *BAD_TAPS):
        raise ValueError(f"unknown bad tap {bad!r}; one of {', '.join(BAD_TAPS)}")
    if TagKind(tag.kind) not in NFC_KINDS:
        raise ValueError("an NFC tap needs a chassis chip or a plate NFC tag")
    keyset = keys.get_store().keyset(tag.batch.key_id)
    uid = bytes.fromhex(tag.uid)
    counter, letters, meta = tag.sim_counter, "CC", keyset.meta
    if bad == "replay":
        counter = max(tag.sim_counter - 1, 0)
    elif bad == "backwards":
        counter = max(tag.sim_counter - 2, 0)
    elif bad == "jump":
        counter = tag.sim_counter + int(settings_store.get_value("TAG_COUNTER_MAX_JUMP")) + 5
    elif bad == "tamper_open":
        letters = "OO"
    elif bad == "foreign_key":
        meta = _foreign_key(keyset.meta, uid, counter)
    if bad == "unknown_uid":
        uid = bytes.fromhex(_new_id(tag.kind))
    file_key = crypto.diversify(keyset.file, uid, system_id=crypto.SYSTEM_IDS[tag.kind])
    mac = crypto.sdm_mac(file_key, uid, counter, f"{letters}&m=".encode())
    if bad == "wrong_cmac":
        mac = bytes([mac[0] ^ 0xFF]) + mac[1:]
    if bad in (None, "wrong_cmac", "tamper_open", "jump"):
        tag.sim_counter = counter + 1
        tag.save(update_fields=["sim_counter", "updated_at"])
    picc = crypto.encrypt_picc(meta, uid, counter, _padding(uid, counter))
    return _url(tag.kind, keyset.key_id, picc, letters, mac)


# ------------------------------------------------------------------ UHF


def _challenge(tag: Tag, counter: int) -> bytes:
    return hashlib.sha256(bytes.fromhex(tag.uid) + counter.to_bytes(4, "little")).digest()[
        : crypto.TAM_CHALLENGE_LEN
    ]


def read(tag: Tag, *, bad: str | None = None) -> UhfRead:
    """What a UHF reader gets from the tag (and from its TAM1 exchange)."""
    require_enabled()
    if bad not in (None, *BAD_READS):
        raise ValueError(f"unknown bad read {bad!r}; one of {', '.join(BAD_READS)}")
    keyset = keys.get_store().keyset(tag.batch.key_id)
    if keyset.uhf is None:
        raise ValueError("the key set has no UHF key")
    tid = bytes.fromhex(tag.uid)
    counter = max(tag.sim_counter - 1, 0) if bad == "replay" else tag.sim_counter
    challenge = _challenge(tag, counter)
    key = crypto.diversify(keyset.uhf, tid, system_id=crypto.SYSTEM_IDS[tag.kind])
    answer = crypto.tam1_response(key, challenge, tid)
    if bad == "wrong_answer":
        answer = bytes([answer[0] ^ 0xFF]) + answer[1:]
    if bad in (None, "wrong_answer", "no_tam"):
        tag.sim_counter = counter + 1
        tag.save(update_fields=["sim_counter", "updated_at"])
    if bad == "unknown":
        return UhfRead(tid=_new_id(tag.kind), epc="3034" + os.urandom(10).hex().upper())
    if bad == "no_tam":
        return UhfRead(tid=tag.uid, epc=tag.epc)
    return UhfRead(tid=tag.uid, epc=tag.epc, challenge=challenge, response=answer)


# ------------------------------------------------------------------ a reader (X13.4)


def read_item(
    tag: Tag,
    *,
    bad: str | None = None,
    at: datetime | None = None,
    latitude: float | None = None,
    longitude: float | None = None,
    rssi: int = -48,
) -> dict[str, Any]:
    """One read as a reader sends it (the generic HTTP adapter's JSON row)."""
    got = read(tag, bad=bad)
    item: dict[str, Any] = {"tid": got.tid, "epc": got.epc, "rssi": rssi, "antenna": 1}
    if got.challenge and got.response:
        item["challenge"] = got.challenge.hex()
        item["response"] = got.response.hex()
    if at is not None:
        item["time"] = at.isoformat()
    if latitude is not None and longitude is not None:
        item["lat"], item["lon"] = latitude, longitude
    return item


def signed_request(
    reader: Any, items: list[dict[str, Any]], *, now: datetime | None = None
) -> tuple[bytes, dict[str, str]]:
    """The body and the headers a reader would send, signed with its credential. Development
    only: it reads the credential back from the database."""
    from integrations.readers import sign

    from . import readers

    require_enabled()
    body = json.dumps({"reads": items}, separators=(",", ":")).encode("utf-8")
    stamp = int((now or timezone.now()).timestamp())
    return body, {
        "X-Reader-Id": reader.code,
        "X-Reader-Timestamp": str(stamp),
        "X-Reader-Signature": sign(readers.secret_of(reader), reader.code, stamp, body),
    }


def send(reader: Any, items: list[dict[str, Any]], *, now: datetime | None = None) -> Any:
    """Send the reads through the real endpoint (signature check, rules and all) without a
    network: the request goes to the view in this process."""
    from rest_framework.test import APIRequestFactory

    from .views import ReadIngestView

    body, headers = signed_request(reader, items, now=now)
    request = APIRequestFactory().post(
        "/api/v1/tags/reads/",
        data=body,
        content_type="application/json",
        **{"HTTP_" + k.upper().replace("-", "_"): v for k, v in headers.items()},
    )
    return ReadIngestView.as_view()(request)
