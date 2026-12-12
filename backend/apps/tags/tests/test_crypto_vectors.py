"""X13.1: the cryptography against the published vectors, exactly (RFC 4493, NXP AN10922, NXP
AN12196). A failure here means the arrangement of the messages is wrong, not the library."""

import pytest

from apps.tags import crypto

# The vectors are published test data, not secrets.
RFC_KEY = bytes.fromhex("2b7e151628aed2a6abf7158809cf4f3c")  # gitleaks:allow
RFC_MSG = bytes.fromhex(
    "6bc1bee22e409f96e93d7e117393172aae2d8a571e03ac9c9eb76fac45af8e51"
    "30c81c46a35ce411e5fbc1191a0a52eff69f2445df4f9b17ad2b417be66c3710"
)


@pytest.mark.parametrize(
    ("length", "expected"),
    [
        (0, "bb1d6929e95937287fa37d129b756746"),
        (16, "070a16b46b4d4144f79bdd9dd04a287c"),
        (40, "dfa66747de9ae63030ca32611497c827"),
        (64, "51f0bebf7e3b9d92fc49741779363cfe"),
    ],
)
def test_aes_cmac_rfc4493(length, expected):
    assert crypto.cmac(RFC_KEY, RFC_MSG[:length]).hex() == expected


def test_diversification_an10922():
    """AN10922 §2.2.1: master key, UID 04782E21801D80, AID 3042F5, system id 'NXP Abu'."""
    master = bytes.fromhex("00112233445566778899AABBCCDDEEFF")  # gitleaks:allow
    key = crypto.diversify(
        master,
        bytes.fromhex("04782E21801D80"),
        aid=bytes.fromhex("3042F5"),
        system_id=bytes.fromhex("4E585020416275"),
    )
    assert key.hex().upper() == "A8DD63A3B89D54B37CA802473FDA9175"


def test_diversification_differs_by_uid_and_by_kind():
    master = bytes(range(16))
    uid_a, uid_b = bytes.fromhex("04000000000001"), bytes.fromhex("04000000000002")
    a = crypto.diversify(master, uid_a, system_id=crypto.SYSTEM_IDS["CHASSIS_CHIP"])
    assert a != crypto.diversify(master, uid_b, system_id=crypto.SYSTEM_IDS["CHASSIS_CHIP"])
    assert a != crypto.diversify(master, uid_a, system_id=crypto.SYSTEM_IDS["PLATE_NFC"])


def test_diversification_refuses_a_wrong_length():
    with pytest.raises(crypto.TagCryptoError):
        crypto.diversify(bytes(16), b"\x04\x01", system_id=b"X")
    with pytest.raises(crypto.TagCryptoError):
        crypto.diversify(bytes(16), bytes(7), system_id=bytes(30))  # input beyond 31 bytes


# AN12196 §4 (SDM with an encrypted PICCData): all keys zero, the URL
#   ...?e=EF963FF7828658A599F3041510671E88&c=94EED9EE65337086
AN12196_PICC = bytes.fromhex("EF963FF7828658A599F3041510671E88")  # gitleaks:allow
AN12196_MAC = "94EED9EE65337086"


def test_picc_data_decrypts_an12196():
    picc = crypto.decrypt_picc(bytes(16), AN12196_PICC)
    assert picc.uid.hex().upper() == "04DE5F1EACC040"
    assert picc.counter == 61


def test_sdm_mac_an12196():
    uid = bytes.fromhex("04DE5F1EACC040")
    assert crypto.sdm_mac(bytes(16), uid, 61).hex().upper() == AN12196_MAC


def test_sdm_mac_changes_with_the_counter_the_uid_and_the_key():
    uid = bytes.fromhex("04DE5F1EACC040")
    base = crypto.sdm_mac(bytes(16), uid, 61)
    assert base != crypto.sdm_mac(bytes(16), uid, 62)
    assert base != crypto.sdm_mac(bytes(16), bytes.fromhex("04DE5F1EACC041"), 61)
    assert base != crypto.sdm_mac(bytes([1]) * 16, uid, 61)
    assert len(base) == crypto.MAC_LEN


def test_a_block_that_is_not_a_tag_is_refused():
    wrong = bytes([0x55]) * 16  # a key that did not make this block
    with pytest.raises(crypto.TagCryptoError):
        crypto.decrypt_picc(wrong, AN12196_PICC)
    with pytest.raises(crypto.TagCryptoError):
        crypto.decrypt_picc(bytes(16), AN12196_PICC[:15])


def test_encrypt_and_decrypt_picc_round_trip():
    key, uid = bytes([7]) * 16, bytes.fromhex("04AABBCCDDEEFF")
    sealed = crypto.encrypt_picc(key, uid, 123456, b"\x01\x02\x03\x04\x05")
    picc = crypto.decrypt_picc(key, sealed)
    assert (picc.uid, picc.counter) == (uid, 123456)
    with pytest.raises(crypto.TagCryptoError):
        crypto.encrypt_picc(key, uid, 1 << 24, b"\x00" * 5)


def test_tam1_test_scheme_round_trip_and_rejects_a_changed_answer():
    key, tid, challenge = bytes([9]) * 16, bytes(range(12)), bytes(range(10))
    answer = crypto.tam1_response(key, challenge, tid)
    assert crypto.tam1_valid(key, challenge, tid, answer)
    assert not crypto.tam1_valid(key, challenge, tid, bytes([answer[0] ^ 1]) + answer[1:])
    assert not crypto.tam1_valid(key, bytes(10), tid, answer)
    assert not crypto.tam1_valid(key, challenge, tid, answer[:8])  # a short answer is not valid
