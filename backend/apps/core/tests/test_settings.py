import importlib

import pytest
from django.conf import settings


@pytest.mark.parametrize("module", ["base", "dev", "test", "prod"])
def test_settings_module_imports(module, monkeypatch):
    monkeypatch.setenv("EMAIL_MODE", "gmail")  # prod refuses mailpit; do not depend on the .env
    monkeypatch.setenv("PAYMENT_ALLOW_MOCK", "true")  # the test env runs the mock gateway (P4.2)
    importlib.import_module(f"config.settings.{module}")


def test_production_refuses_the_mock_payment_gateway_unless_allowed(monkeypatch):
    """P4.2: with PAYMENT_MODE=mock anyone could mark an invoice paid, so prod refuses to start
    unless a demo install opts in with PAYMENT_ALLOW_MOCK=true."""
    from django.core.exceptions import ImproperlyConfigured

    monkeypatch.setenv("EMAIL_MODE", "gmail")
    monkeypatch.setenv("PAYMENT_ALLOW_MOCK", "true")
    prod = importlib.import_module("config.settings.prod")
    assert prod.PAYMENT_MODE == "mock"  # the test settings run the mock gateway
    monkeypatch.delenv("PAYMENT_ALLOW_MOCK")
    with pytest.raises(ImproperlyConfigured):
        importlib.reload(prod)
    monkeypatch.setenv("PAYMENT_ALLOW_MOCK", "true")
    importlib.reload(prod)


def test_core_settings():
    assert settings.AUTH_USER_MODEL == "iam.User"
    assert settings.TIME_ZONE == "Asia/Dhaka"
    assert settings.USE_TZ is True
    assert settings.LANGUAGE_CODE == "bn"
    assert [code for code, _ in settings.LANGUAGES] == ["bn", "en"]
    assert settings.DATABASES["default"]["ENGINE"] == "django.contrib.gis.db.backends.postgis"


def test_email_mailpit_and_gmail_modes(monkeypatch):
    import environ

    from config.settings._email import email_settings

    monkeypatch.setenv("EMAIL_MODE", "mailpit")
    monkeypatch.setenv("MAILPIT_SMTP_HOST", "mailpit")
    mailpit = email_settings(environ.Env())
    assert mailpit["EMAIL_HOST"] == "mailpit" and mailpit["EMAIL_USE_TLS"] is False

    monkeypatch.setenv("EMAIL_MODE", "gmail")
    for name in ("EMAIL_HOST", "EMAIL_PORT", "EMAIL_USE_TLS"):
        monkeypatch.delenv(name, raising=False)  # a developer's .env may override the defaults
    gmail = email_settings(environ.Env())
    assert gmail["EMAIL_HOST"] == "smtp.gmail.com"
    assert gmail["EMAIL_PORT"] == 587 and gmail["EMAIL_USE_TLS"] is True
