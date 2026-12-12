"""The cryptography of the tags (X13.1): pure functions, no database, no settings.

Everything is AES-128 through the ``cryptography`` library (no home-made AES); this module only
arranges the messages the way NXP's application notes say:

* **AN10922** key diversification: ``K_tag = CMAC(K_master, 0x01 || UID || AID || SystemID)``.
* **AN12196** Secure Unique NFC message (SUN) of the NTAG 424 DNA: the tag mirrors an AES-CBC
  encrypted block (``PICCData``: tag byte, UID, read counter) and a truncated CMAC into its URL on
  every tap. The server decrypts ``PICCData`` with the SDM meta-read key, derives the session MAC
  key from the tag's file-read key, the UID and the counter, and checks the CMAC.

The vectors of the three documents are in ``tests/test_crypto_vectors.py`` and are checked exactly.
Nothing here logs; callers must not log a key, a plaintext block or a full CMAC.
"""

import hmac
from dataclasses import dataclass

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.cmac import CMAC

KEY_LEN = 16
UID_LEN = 7
TID_LEN = 12  # a UHF tag's TID
COUNTER_LEN = 3
MAC_LEN = 8  # the SDM MAC is the CMAC cut to 8 bytes (AN12196 §3.4)
PICC_LEN = 16

DSCC_AID = b"DSC"  # the three-byte application id of AN10922 (ours, fixed)
_SV_MAC = bytes.fromhex("3CC300010080")  # AN12196: the label of the session MAC vector (SV2)

__all__ = [
    "SYSTEM_IDS",
    "PiccData",
    "TagCryptoError",
    "cmac",
    "decrypt_picc",
    "diversify",
    "encrypt_picc",
    "same",
    "sdm_mac",
    "session_mac_key",
    "tam1_response",
    "tam1_valid",
]


class TagCryptoError(ValueError):
    """The input is not a valid message (the wrong length, not a tag block). A wrong CMAC is not an
    error: ``sdm_mac`` returns the value to compare."""


def cmac(key: bytes, message: bytes) -> bytes:
    """AES-CMAC (RFC 4493), 16 bytes."""
    if len(key) != KEY_LEN:
        raise TagCryptoError("an AES-128 key is 16 bytes")
    c = CMAC(algorithms.AES(key))
    c.update(message)
    return c.finalize()


def same(a: bytes, b: bytes) -> bool:
    """Compare two secrets-derived values in constant time."""
    return hmac.compare_digest(a, b)


def diversify(master: bytes, uid: bytes, *, system_id: bytes, aid: bytes = DSCC_AID) -> bytes:
    """AN10922, AES-128: one key per tag from the master key and the UID (and the kind, through
    ``system_id``, so a key made for a chassis chip is not a plate's key). The input is at most
    31 bytes (``1 + 7 + 3 + len(system_id)``), which AN10922 allows for AES-128."""
    if len(uid) not in (UID_LEN, TID_LEN) or len(aid) != 3:
        raise TagCryptoError("the ID is a 7-byte UID or a 12-byte TID, and AID is 3 bytes")
    data = b"\x01" + uid + aid + system_id
    if len(data) > 31:
        raise TagCryptoError("the diversification input is longer than 31 bytes")
    return cmac(master, data)


@dataclass(frozen=True)
class PiccData:
    uid: bytes
    counter: int  # the SDM read counter (a tap number, 24 bits)


def _cbc_zero_iv(key: bytes, data: bytes, *, decrypt: bool) -> bytes:
    if len(key) != KEY_LEN:
        raise TagCryptoError("an AES-128 key is 16 bytes")
    if len(data) != PICC_LEN:
        raise TagCryptoError("PICCData is one 16-byte block")
    cipher = Cipher(algorithms.AES(key), modes.CBC(bytes(16)))
    op = cipher.decryptor() if decrypt else cipher.encryptor()
    return op.update(data) + op.finalize()


def decrypt_picc(meta_key: bytes, encrypted: bytes) -> PiccData:
    """Decrypt the mirrored ``PICCData`` (AES-128-CBC, zero IV): tag byte ``0xC7`` (UID and read
    counter mirrored, 7-byte UID), the UID, the counter (3 bytes, least significant first) and
    random padding. A block that does not have that shape was not made with this key."""
    plain = _cbc_zero_iv(meta_key, encrypted, decrypt=True)
    tag = plain[0]
    if (tag & 0xC0) != 0xC0 or (tag & 0x0F) != UID_LEN:
        raise TagCryptoError("not a PICCData block of this key")
    return PiccData(
        uid=plain[1 : 1 + UID_LEN],
        counter=int.from_bytes(plain[1 + UID_LEN : 1 + UID_LEN + COUNTER_LEN], "little"),
    )


def encrypt_picc(meta_key: bytes, uid: bytes, counter: int, padding: bytes) -> bytes:
    """What a personalised tag does on a tap (used by the simulator and the tests)."""
    if len(uid) != UID_LEN or not 0 <= counter < 1 << 24 or len(padding) != 5:
        raise TagCryptoError("bad PICCData fields")
    plain = bytes([0xC7]) + uid + counter.to_bytes(COUNTER_LEN, "little") + padding
    return _cbc_zero_iv(meta_key, plain, decrypt=False)


def session_mac_key(file_read_key: bytes, uid: bytes, counter: int) -> bytes:
    """AN12196 §3.3: ``CMAC(SDMFileReadKey, 3CC3 0001 0080 || UID || SDMReadCtr)``."""
    return cmac(file_read_key, _SV_MAC + uid + counter.to_bytes(COUNTER_LEN, "little"))


def sdm_mac(file_read_key: bytes, uid: bytes, counter: int, mac_input: bytes = b"") -> bytes:
    """The 8 bytes the tag writes into the URL: the CMAC of ``mac_input`` under the session MAC
    key, keeping the bytes at the odd positions (AN12196 §3.4). ``mac_input`` is the ASCII text of
    the URL between the offsets the tag was personalised with (empty in the application note's
    example; the tamper status when the chip reports it)."""
    full = cmac(session_mac_key(file_read_key, uid, counter), mac_input)
    return bytes(full[i] for i in range(1, 16, 2))


# ---- the kinds' system ids (AN10922 "SystemIdentifier"): a key made for one kind is not another's
SYSTEM_IDS = {
    "CHASSIS_CHIP": b"DSCC-CHASSIS",
    "PLATE_NFC": b"DSCC-PLATE-NFC",
    "PLATE_UHF": b"DSCC-PLATE-UHF",
    "BODY_UHF": b"DSCC-BODY-UHF",
}


# ---- UHF authentication (UCODE DNA, ISO/IEC 29167-10 TAM1)
# The tag answers a challenge from the reader with one AES-128 block made with its own key, so a
# copied EPC proves nothing. The reader (or the gateway, X13.4) sends the challenge and the answer;
# the server checks the answer with the tag's diversified key. ``tam1_response`` is the
# **test-vector scheme** the simulator and the tests use: one AES block over the 10-byte challenge
# and the last six
# bytes of the TID. The framing of a real chip's answer (ISO/IEC 29167-10 and the vendor's reader
# firmware) replaces it behind the same two functions when real chips arrive and the hardware
# acceptance test (X13.5, ``docs/HARDWARE.md``) has been run: until then a real read never counts as
# authenticated.
TAM_CHALLENGE_LEN = 10


def tam1_response(key: bytes, challenge: bytes, tid: bytes) -> bytes:
    if len(key) != KEY_LEN or len(challenge) != TAM_CHALLENGE_LEN or len(tid) != TID_LEN:
        raise TagCryptoError("bad TAM1 inputs")
    block = challenge + tid[-6:]
    op = Cipher(algorithms.AES(key), modes.ECB()).encryptor()  # noqa: S305 - one block, no chaining
    return op.update(block) + op.finalize()


def tam1_valid(key: bytes, challenge: bytes, tid: bytes, response: bytes) -> bool:
    try:
        return same(tam1_response(key, challenge, tid), response)
    except TagCryptoError:
        return False
