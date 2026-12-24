"""Production settings check (X18-T8, ``manage.py check --deploy``).

Fails for a production install (``ENV=production`` or the ``config.settings.prod`` module) when a
development aid is on or a safety value is the default. Demonstration installs that knowingly keep
the mock payment or the mock NID portal say so with ``PAYMENT_ALLOW_MOCK`` / ``NID_ALLOW_MOCK``.
Nothing here prints a value of a secret: only the name of the setting that is wrong.
"""

from __future__ import annotations

import os

from django.conf import settings
from django.core.checks import Error, Tags, register

_DEFAULT_HOSTS = {"localhost", "127.0.0.1", "backend"}


def is_production() -> bool:
    module = os.environ.get("DJANGO_SETTINGS_MODULE", "")
    return os.environ.get("ENV", "").lower() == "production" or module.endswith(".prod")


def _db_flag(code: str) -> bool:
    from apps.core import settings_store

    try:
        return bool(settings_store.get_value(code))
    except Exception:
        return False


def production_problems() -> list[tuple[str, str]]:
    """(id, message) for each wrong value; an empty list means the install is fit for production."""
    found: list[tuple[str, str]] = []
    key = str(settings.SECRET_KEY)
    if settings.DEBUG:
        found.append(("dscc.P001", "DEBUG must be off in production."))
    if key.startswith(("insecure", "django-insecure")) or len(key) < 50:
        found.append(("dscc.P002", "DJANGO_SECRET_KEY is the default or too short."))
    hosts = set(settings.ALLOWED_HOSTS)
    if not hosts or "*" in hosts or hosts <= _DEFAULT_HOSTS:
        found.append(("dscc.P003", "DJANGO_ALLOWED_HOSTS must name the real host names."))
    if getattr(settings, "DEMO_DATES_POSSIBLE", False) or _db_flag("DEMO_ANY_INSPECTION_DATE"):
        found.append(("dscc.P004", "DEMO_ANY_INSPECTION_DATE must be off in production."))
    if _db_flag("COUNTERSIGN_SAME_OFFICER_ALLOWED"):
        found.append(("dscc.P005", "COUNTERSIGN_SAME_OFFICER_ALLOWED must be off in production."))
    if settings.PAYMENT_MODE == "mock" and not _env_true("PAYMENT_ALLOW_MOCK"):
        found.append(("dscc.P006", "PAYMENT_MODE=mock is not allowed in production."))
    if settings.NID_VERIFY_PROVIDER == "mock" and not _env_true("NID_ALLOW_MOCK"):
        found.append(("dscc.P007", "NID_VERIFY_PROVIDER=mock is not allowed in production."))
    if settings.DEMO_KEEP_PASSWORDS and not settings.ALLOW_DEMO_SEED:
        found.append(("dscc.P008", "DEMO_KEEP_PASSWORDS is only for a demonstration install."))
    if _open_to_others(getattr(settings, "TAG_KEYS_FILE", "")):
        found.append(("dscc.P009", "TAG_KEYS_FILE must be open to its owner only (chmod 400)."))
    return found


def _open_to_others(path: str) -> bool:
    try:
        return bool(path) and bool(os.stat(path).st_mode & 0o077)
    except OSError:  # a missing file is reported where the keys are read
        return False


def _env_true(name: str) -> bool:
    return os.environ.get(name, "").lower() in {"1", "true", "yes"}


@register(Tags.security, deploy=True)
def production_settings(app_configs, **kwargs):
    if not is_production():
        return []
    return [Error(msg, id=code) for code, msg in production_problems()]
