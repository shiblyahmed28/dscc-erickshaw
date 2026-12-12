"""The files exchanged with a chip supplier (X13.1; formats in ``docs/HARDWARE.md``).

* **Encoding file** (DSCC to the supplier): what the supplier must write into the blank chips: the
  batch, the kind, the key id, the NDEF template and the diversification rule, and the UIDs when
  DSCC knows them. It holds **no key**: the supplier gets the master keys through the key ceremony,
  not through this file. It is encrypted and authenticated (AES-256-GCM) with a secret DSCC shares
  with that supplier, so only that supplier can read it and nobody can change it on the way.
* **Manifest** (the supplier to DSCC): the chips it encoded (UID, and TID and EPC for UHF). It is
  signed (HMAC-SHA256 with the same shared secret) and DSCC refuses one whose signature fails.

Both secrets come from the key file (``keys``) and are never written to a log or the database.
"""

import base64
import hashlib
import hmac
import json
import os
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from django.utils import timezone

from apps.core.exceptions import BusinessRuleError

from . import crypto, keys
from .enums import NFC_KINDS, TagKind
from .models import TagBatch

ENCODING_FORMAT = "dscc-tag-encoding/1"
MANIFEST_FORMAT = "dscc-tag-manifest/1"

_PATH_OF_KIND = {TagKind.CHASSIS_CHIP: "chassis", TagKind.PLATE_NFC: "plate"}


def host() -> str:
    """The address tags point at: the officer portal's origin (it is where a tap is opened)."""
    from django.conf import settings

    return str(getattr(settings, "OFFICER_BASE_URL", "") or settings.PUBLIC_BASE_URL).rstrip("/")


def _derive(secret: bytes, info: str, length: int) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=length, salt=None, info=info.encode()).derive(
        secret
    )


def _canonical(data: dict[str, Any]) -> bytes:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def _secret_of(supplier: str) -> bytes:
    try:
        return keys.get_store().supplier_secret(supplier)
    except keys.TagKeyError as exc:
        raise BusinessRuleError.from_code(
            "TAG_KEYS_NOT_CONFIGURED"
            if exc.code == "KEYS_NOT_CONFIGURED"
            else "TAG_SUPPLIER_UNKNOWN"
        ) from exc


def ndef_template(kind: str, key_id: str, host: str) -> str | None:
    """The URL a tag mirrors on each tap; ``{PICC}`` (32 hex, encrypted UID and counter), ``{TT}``
    (the two tamper letters) and ``{MAC}`` (16 hex) are filled by the chip."""
    path = _PATH_OF_KIND.get(TagKind(kind))
    if path is None:
        return None  # a UHF tag has no URL
    return f"{host.rstrip('/')}/t/{path}?k={key_id}&p={{PICC}}&s={{TT}}&m={{MAC}}"


def build_encoding_file(batch: TagBatch, *, blank_uids: list[str], host: str) -> bytes:
    secret = _secret_of(batch.supplier)
    payload = {
        "format": ENCODING_FORMAT,
        "batch": batch.batch_no,
        "kind": batch.kind,
        "supplier": batch.supplier,
        "key_id": batch.key_id,
        "quantity": batch.quantity,
        "uids": blank_uids,
        "created_at": timezone.now().isoformat(),
        "template": ndef_template(batch.kind, batch.key_id, host),
        "sdm": {
            "meta_read": "SDMMetaReadKey decrypts PICCData (UID mirrored, counter mirrored)",
            "file_read": "SDMFileReadKey, diversified per tag (AN10922)",
            "mac_input": "the ASCII from the tamper letters to the MAC value, e.g. 'CC&m='",
        },
        "diversification": {
            "algorithm": "AN10922-AES128-CMAC",
            "input": "0x01 || UID || AID || SystemID",
            "aid_hex": crypto.DSCC_AID.hex(),
            "system_id_hex": crypto.SYSTEM_IDS[batch.kind].hex(),
        },
    }
    header = {"v": 1, "supplier": batch.supplier, "batch": batch.batch_no, "key_id": batch.key_id}
    nonce = os.urandom(12)  # a nonce is never reused under one key
    sealed = AESGCM(_derive(secret, ENCODING_FORMAT, 32)).encrypt(
        nonce, _canonical(payload), _canonical(header)
    )
    return json.dumps(
        {
            **header,
            "alg": "AES-256-GCM",
            "nonce": base64.b64encode(nonce).decode(),
            "ct": base64.b64encode(sealed).decode(),
        },
        indent=2,
    ).encode()


def open_encoding_file(data: bytes, supplier: str) -> dict[str, Any]:
    """What the supplier's tool (and the tests) do: authenticate and decrypt the file."""
    secret = _secret_of(supplier)
    try:
        wrapper = json.loads(data)
        header = {k: wrapper[k] for k in ("v", "supplier", "batch", "key_id")}
        plain = AESGCM(_derive(secret, ENCODING_FORMAT, 32)).decrypt(
            base64.b64decode(wrapper["nonce"]),
            base64.b64decode(wrapper["ct"]),
            _canonical(header),
        )
        return json.loads(plain)
    except (ValueError, KeyError, TypeError, InvalidTag) as exc:
        raise BusinessRuleError.from_code("TAG_ENCODING_FILE_INVALID") from exc


def sign_manifest(supplier: str, payload: dict[str, Any]) -> bytes:
    """What the supplier's tool (and the simulator) do to a manifest: add its signature."""
    secret = _secret_of(supplier)
    body = {**payload, "format": MANIFEST_FORMAT, "supplier": supplier}
    body.pop("hmac", None)
    mac = hmac.new(_derive(secret, MANIFEST_FORMAT, 32), _canonical(body), hashlib.sha256)
    return json.dumps({**body, "hmac": mac.hexdigest()}, indent=2).encode()


def read_manifest(batch: TagBatch, data: bytes) -> list[dict[str, str]]:
    """Check the signature and that the manifest is this batch's; return the chips as
    ``[{"uid", "epc"}]`` with the UIDs normalised. A refusal is a ``BusinessRuleError``."""
    from .services import normalise_uid  # local: services imports this module

    try:
        body = json.loads(data)
        given = str(body.pop("hmac"))
        if body.get("format") != MANIFEST_FORMAT:
            raise ValueError("format")
        supplier = str(body["supplier"])
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise BusinessRuleError.from_code("TAG_MANIFEST_INVALID") from exc
    if supplier != batch.supplier:
        raise BusinessRuleError.from_code("TAG_MANIFEST_MISMATCH")
    expected = hmac.new(
        _derive(_secret_of(supplier), MANIFEST_FORMAT, 32), _canonical(body), hashlib.sha256
    ).hexdigest()
    if not hmac.compare_digest(expected.encode(), str(given).encode()):
        raise BusinessRuleError.from_code("TAG_MANIFEST_INVALID")
    rows = body.get("tags")
    if (
        body.get("batch") != batch.batch_no
        or body.get("kind") != batch.kind
        or not isinstance(rows, list)
        or len(rows) != batch.quantity
    ):
        raise BusinessRuleError.from_code("TAG_MANIFEST_MISMATCH")
    entries: list[dict[str, str]] = []
    for row in rows:
        if not isinstance(row, dict):
            raise BusinessRuleError.from_code("TAG_MANIFEST_INVALID")
        # a UHF tag is identified by its TID; an NFC tag by its UID
        raw = row.get("uid") if batch.kind in NFC_KINDS else row.get("tid")
        entry = {"uid": normalise_uid(batch.kind, raw)}
        if row.get("epc"):
            entry["epc"] = str(row["epc"]).upper()[:48]
        entries.append(entry)
    if len({e["uid"] for e in entries}) != len(entries):
        raise BusinessRuleError.from_code("TAG_MANIFEST_DUPLICATE")
    return entries
