"""X13.1: where the master keys come from, and that they stay out of sight."""

import json
import logging
import os

import pytest

from apps.tags import keys

HEX = "0123456789abcdef"


def key_file(tmp_path, data, name="keys.json"):
    path = tmp_path / name
    path.write_text(json.dumps(data), encoding="utf-8")
    os.chmod(path, 0o600)
    return str(path)


def good(key_id="PROD-A"):
    return {
        "keys": {key_id: {"meta": "11" * 16, "file": "22" * 16, "uhf": "33" * 16}},
        "suppliers": {"ACME": "44" * 32},
    }


def test_the_test_keys_exist_only_while_the_simulator_is_on(settings):
    assert keys.get_store().keyset(keys.TEST_KEY_ID).key_id == keys.TEST_KEY_ID
    settings.TAG_SIMULATOR_ENABLED = False
    with pytest.raises(keys.TagKeyError) as exc:
        keys.get_store().keyset(keys.TEST_KEY_ID)
    assert exc.value.code == "KEYS_NOT_CONFIGURED"  # nothing configured at all


def test_a_key_file_is_read_by_key_id(settings, tmp_path):
    settings.TAG_KEYS_FILE = key_file(tmp_path, good())
    store = keys.get_store()
    assert store.key_ids() == ["PROD-A", "TEST-1"]
    one = store.keyset("PROD-A")
    assert (one.meta, one.file, one.uhf) == (
        bytes([0x11]) * 16,
        bytes([0x22]) * 16,
        bytes([0x33]) * 16,
    )
    assert store.supplier_secret("ACME") == bytes([0x44]) * 32
    with pytest.raises(keys.TagKeyError) as exc:
        store.keyset("PROD-B")
    assert exc.value.code == "UNKNOWN_KEY"
    with pytest.raises(keys.TagKeyError) as exc:
        store.supplier_secret("NOBODY")
    assert exc.value.code == "UNKNOWN_SUPPLIER"


def test_production_refuses_test_key_ids_even_in_its_file(settings, tmp_path, caplog):
    data = good()
    data["keys"]["TEST-9"] = data["keys"]["PROD-A"]
    data["suppliers"]["TEST-SUPPLIER"] = "55" * 32
    settings.TAG_KEYS_FILE = key_file(tmp_path, data)
    settings.TAG_SIMULATOR_ENABLED = False
    with caplog.at_level(logging.WARNING):
        store = keys.get_store()
    assert store.key_ids() == ["PROD-A"]
    assert store.supplier_ids() == ["ACME"]
    assert "TEST-9" in caplog.text and "11" * 16 not in caplog.text


@pytest.mark.parametrize(
    "content",
    [
        "not json",
        json.dumps([]),
        json.dumps({"keys": {"K": {"meta": "11" * 15, "file": "22" * 16}}}),  # 15 bytes
        json.dumps({"keys": {"K": {"meta": "zz" * 16, "file": "22" * 16}}}),  # not hex
        json.dumps({"keys": {"K": "nope"}}),
        json.dumps({"suppliers": {"S": "11" * 16}}),  # 16 bytes, not 32
    ],
)
def test_a_bad_key_file_is_refused_and_says_nothing_about_its_content(settings, tmp_path, content):
    path = tmp_path / "bad.json"
    path.write_text(content, encoding="utf-8")
    settings.TAG_KEYS_FILE = str(path)
    with pytest.raises(keys.TagKeyError) as exc:
        keys.get_store()
    assert exc.value.code == "KEY_FILE_INVALID" and "11" not in str(exc.value)


def test_a_missing_key_file_is_refused(settings, tmp_path):
    settings.TAG_KEYS_FILE = str(tmp_path / "absent.json")
    with pytest.raises(keys.TagKeyError) as exc:
        keys.get_store()
    assert exc.value.code == "KEY_FILE_INVALID"


def test_the_store_follows_the_file_when_it_changes(settings, tmp_path):
    path = key_file(tmp_path, good("PROD-A"))
    settings.TAG_KEYS_FILE = path
    assert "PROD-A" in keys.get_store().key_ids()
    key_file(tmp_path, good("PROD-B"))
    os.utime(path, ns=(1, os.stat(path).st_mtime_ns + 5_000_000_000))  # a later change time
    assert "PROD-B" in keys.get_store().key_ids()


def test_a_key_set_and_a_store_never_print_a_key():
    one = keys.get_store().keyset(keys.TEST_KEY_ID)
    shown = f"{one!r} {keys.get_store()!r} {one}"
    assert one.uhf is not None
    for secret in (one.meta.hex(), one.file.hex(), one.uhf.hex()):
        assert secret not in shown


def test_production_settings_refuse_the_tag_simulator():
    """Rule 18, in its own process: the simulator and its test keys never run in production."""
    import subprocess
    import sys

    from django.conf import settings as django_settings

    result = subprocess.run(
        [sys.executable, "-c", "import config.settings.prod"],
        cwd=django_settings.BASE_DIR,
        env={
            **os.environ,
            "TAG_SIMULATOR_ENABLED": "true",
            "PII_ENCRYPTION_KEY": "test-only",
            "PII_HASH_PEPPER": "test-only",
            "RIDE_JWT_SIGNING_KEY": "test-only-0123456789-0123456789-0123",
        },
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "ImproperlyConfigured: TAG_SIMULATOR_ENABLED" in result.stderr


def test_the_second_switch_lets_a_demo_install_keep_the_simulator():
    import subprocess
    import sys

    from django.conf import settings as django_settings

    result = subprocess.run(
        [sys.executable, "-c", "import config.settings.prod"],
        cwd=django_settings.BASE_DIR,
        env={
            **os.environ,
            "TAG_SIMULATOR_ENABLED": "true",
            "TAG_ALLOW_SIMULATOR": "true",
            "PII_ENCRYPTION_KEY": "test-only",
            "PII_HASH_PEPPER": "test-only",
            "RIDE_JWT_SIGNING_KEY": "test-only-0123456789-0123456789-0123",
        },
        capture_output=True,
        text=True,
        check=False,
    )
    assert "TAG_SIMULATOR_ENABLED" not in result.stderr  # stopped, if at all, for another reason
