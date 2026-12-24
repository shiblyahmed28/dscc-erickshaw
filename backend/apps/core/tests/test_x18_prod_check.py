"""X18-T8: the production settings check names every wrong value, and only those."""

import pytest
from django.core.checks import run_checks

from apps.core import checks, settings_store


@pytest.fixture
def good(settings, monkeypatch):
    settings.DEBUG = False
    settings.SECRET_KEY = "k" * 60
    settings.ALLOWED_HOSTS = ["erickshaw.example.org"]
    settings.DEMO_DATES_POSSIBLE = False
    settings.PAYMENT_MODE = "sslcommerz"
    settings.DEMO_KEEP_PASSWORDS = False
    settings.ALLOW_DEMO_SEED = False
    settings.NID_VERIFY_PROVIDER = "ec"
    monkeypatch.delenv("PAYMENT_ALLOW_MOCK", raising=False)
    monkeypatch.delenv("NID_ALLOW_MOCK", raising=False)


def _ids():
    return {code for code, _ in checks.production_problems()}


@pytest.mark.django_db
def test_a_right_install_has_no_problem(good):
    assert _ids() == set()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("change", "code"),
    [
        (("DEBUG", True), "dscc.P001"),
        (("SECRET_KEY", "insecure-dev-only-change-me"), "dscc.P002"),
        (("ALLOWED_HOSTS", ["localhost", "backend"]), "dscc.P003"),
        (("ALLOWED_HOSTS", ["*"]), "dscc.P003"),
        (("DEMO_DATES_POSSIBLE", True), "dscc.P004"),
        (("PAYMENT_MODE", "mock"), "dscc.P006"),
        (("NID_VERIFY_PROVIDER", "mock"), "dscc.P007"),
        (("DEMO_KEEP_PASSWORDS", True), "dscc.P008"),
    ],
)
def test_each_wrong_value_is_named(good, settings, change, code):
    setattr(settings, *change)
    assert code in _ids()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("setting", "code"),
    [("DEMO_ANY_INSPECTION_DATE", "dscc.P004"), ("COUNTERSIGN_SAME_OFFICER_ALLOWED", "dscc.P005")],
)
def test_the_two_master_settings_must_be_off(good, setting, code):
    settings_store.save_current(setting, True, group="system")
    assert code in _ids()


@pytest.mark.django_db
def test_a_tag_key_file_others_can_read_is_named(good, settings, tmp_path):
    """X11 I-04: the chip keys must be readable by the service only."""
    keys = tmp_path / "tag-keys.json"
    keys.write_text("{}")
    settings.TAG_KEYS_FILE = str(keys)
    for mode in (0o644, 0o440):
        keys.chmod(mode)
        assert _ids() == {"dscc.P009"}
    keys.chmod(0o400)
    assert _ids() == set()


@pytest.mark.django_db
def test_a_demo_may_keep_the_mocks_when_it_says_so(good, settings, monkeypatch):
    settings.PAYMENT_MODE = "mock"
    settings.NID_VERIFY_PROVIDER = "mock"
    monkeypatch.setenv("PAYMENT_ALLOW_MOCK", "true")
    monkeypatch.setenv("NID_ALLOW_MOCK", "true")
    assert _ids() == set()


@pytest.mark.django_db
def test_the_check_runs_only_for_production(good, settings, monkeypatch):
    settings.DEBUG = True
    monkeypatch.delenv("ENV", raising=False)
    monkeypatch.setenv("DJANGO_SETTINGS_MODULE", "config.settings.test")
    assert not [
        e for e in run_checks(include_deployment_checks=True) if (e.id or "").startswith("dscc.")
    ]
    monkeypatch.setenv("ENV", "production")
    assert "dscc.P001" in {e.id for e in run_checks(include_deployment_checks=True)}
