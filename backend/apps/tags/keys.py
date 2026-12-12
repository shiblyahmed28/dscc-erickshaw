"""The master keys of the tags, by reference (X13.1).

A tag's keys are never stored in the database: each tag's keys are **diversified** from a master
key and its UID (``crypto.diversify``), so only the masters need protection. The masters live in a
secrets file the backend container reads (``TAG_KEYS_FILE``; in production an HSM-backed secret or
a file only the backend can read), by **key id**, so a key can be rotated by giving the next batch
a new id while the old id keeps verifying the tags it made.

File format (JSON)::

    {"keys": {"<key id>": {"meta": "<32 hex>", "file": "<32 hex>", "uhf": "<32 hex>"}},
     "suppliers": {"<supplier id>": "<64 hex>"}}

``meta`` decrypts the mirrored PICCData (shared by a key id: the UID cannot be known before it is
decrypted), ``file`` is diversified per tag into the SDM file-read key, ``uhf`` is diversified per
tag for the UCODE DNA authentication, and a supplier secret protects the files exchanged with that
supplier. The key ceremony and the rotation steps are in ``docs/SECURITY.md``.

Development and tests use the fixed **test keys** below (key ids ``TEST-…``). They exist only while
``TAG_SIMULATOR_ENABLED`` is on, so a production install, where it is off, refuses them even when
they are written in its file (hard rule 18). Nothing in this module logs a key.
"""

import json
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from django.conf import settings

logger = logging.getLogger(__name__)

TEST_PREFIX = "TEST-"
TEST_KEY_ID = "TEST-1"
TEST_SUPPLIER = "TEST-SUPPLIER"


class TagKeyError(Exception):
    """A key is missing or the key file is unusable. ``code`` is one of KEYS_NOT_CONFIGURED,
    UNKNOWN_KEY, UNKNOWN_SUPPLIER, KEY_FILE_INVALID; the message never holds a key."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class KeySet:
    key_id: str
    meta: bytes
    file: bytes
    uhf: bytes | None = None

    def __repr__(self) -> str:  # a stray log of the object must not print keys
        return f"KeySet({self.key_id!r})"


class KeyStore:
    def __init__(self, keys: dict[str, KeySet], suppliers: dict[str, bytes]) -> None:
        self._keys = keys
        self._suppliers = suppliers

    def keyset(self, key_id: str) -> KeySet:
        found = self._keys.get(key_id)
        if found is None:
            raise TagKeyError("UNKNOWN_KEY" if self._keys else "KEYS_NOT_CONFIGURED")
        return found

    def supplier_secret(self, supplier: str) -> bytes:
        found = self._suppliers.get(supplier)
        if found is None:
            raise TagKeyError("UNKNOWN_SUPPLIER" if self._suppliers else "KEYS_NOT_CONFIGURED")
        return found

    def key_ids(self) -> list[str]:
        return sorted(self._keys)

    def supplier_ids(self) -> list[str]:
        return sorted(self._suppliers)

    def __repr__(self) -> str:
        return f"KeyStore({len(self._keys)} keys, {len(self._suppliers)} suppliers)"


def _pattern(byte: int, n: int = 16) -> bytes:
    return bytes([byte]) * n


def _test_store_parts() -> tuple[dict[str, KeySet], dict[str, bytes]]:
    """Obviously fake keys (repeated bytes). The AN12196 example uses all-zero keys; the tests of
    ``crypto`` use those directly, these are the ones the simulator personalises tags with."""
    keys = {TEST_KEY_ID: KeySet(TEST_KEY_ID, _pattern(0x11), _pattern(0x22), _pattern(0x33))}
    return keys, {TEST_SUPPLIER: _pattern(0x44, 32)}


def simulator_enabled() -> bool:
    return bool(getattr(settings, "TAG_SIMULATOR_ENABLED", False))


def _hex(value: Any, length: int) -> bytes:
    try:
        raw = bytes.fromhex(str(value))
    except ValueError as exc:
        raise TagKeyError("KEY_FILE_INVALID") from exc
    if len(raw) != length:
        raise TagKeyError("KEY_FILE_INVALID")
    return raw


def _read_file(path: str) -> tuple[dict[str, KeySet], dict[str, bytes]]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise TagKeyError("KEY_FILE_INVALID") from exc
    if not isinstance(data, dict):
        raise TagKeyError("KEY_FILE_INVALID")
    keys: dict[str, KeySet] = {}
    for key_id, row in (data.get("keys") or {}).items():
        if not isinstance(row, dict):
            raise TagKeyError("KEY_FILE_INVALID")
        uhf = row.get("uhf")
        keys[str(key_id)] = KeySet(
            str(key_id),
            _hex(row.get("meta"), 16),
            _hex(row.get("file"), 16),
            _hex(uhf, 16) if uhf else None,
        )
    suppliers = {str(k): _hex(v, 32) for k, v in (data.get("suppliers") or {}).items()}
    return keys, suppliers


_cache: dict[str, Any] = {}


def get_store() -> KeyStore:
    """The store for the current settings. Cached until the file changes or the simulator switch
    does; a bad file raises ``TagKeyError("KEY_FILE_INVALID")`` every time (it is never half
    loaded)."""
    path = str(getattr(settings, "TAG_KEYS_FILE", "") or "")
    simulated = simulator_enabled()
    try:
        stamp = os.stat(path).st_mtime_ns if path else 0
    except OSError:
        stamp = -1
    token = (path, stamp, simulated)
    if _cache.get("token") == token:
        return _cache["store"]
    keys: dict[str, KeySet] = {}
    suppliers: dict[str, bytes] = {}
    if path:
        keys, suppliers = _read_file(path)
        if os.stat(path).st_mode & 0o077:
            logger.warning("the tag key file is readable by more than its owner")
    if simulated:
        test_keys, test_suppliers = _test_store_parts()
        keys = {**keys, **test_keys}
        suppliers = {**suppliers, **test_suppliers}
    else:
        refused = [k for k in (*keys, *suppliers) if k.startswith(TEST_PREFIX)]
        if refused:
            logger.warning("test key ids are refused while the tag simulator is off: %s", refused)
        keys = {k: v for k, v in keys.items() if not k.startswith(TEST_PREFIX)}
        suppliers = {k: v for k, v in suppliers.items() if not k.startswith(TEST_PREFIX)}
    store = KeyStore(keys, suppliers)
    _cache.update(token=token, store=store)
    return store


def reset_cache() -> None:
    _cache.clear()
