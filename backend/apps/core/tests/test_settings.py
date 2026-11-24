import importlib

import pytest
from django.conf import settings


@pytest.mark.parametrize("module", ["base", "dev", "test", "prod"])
def test_settings_module_imports(module, monkeypatch):
    monkeypatch.setenv("EMAIL_MODE", "gmail")  # prod refuses mailpit; do not depend on the .env
    importlib.import_module(f"config.settings.{module}")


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
