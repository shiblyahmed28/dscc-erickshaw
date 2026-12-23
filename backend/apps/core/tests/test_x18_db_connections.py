"""X18-T9 (B-024): the dev server keeps no connection between requests (it starts a thread for each
request and every thread kept its own, which ran PostgreSQL out of connections under a few parallel
clients); production keeps 60 seconds, one connection for each gunicorn worker."""

import importlib

from django.conf import settings


def _age(module: str) -> int:
    return importlib.import_module(module).DATABASES["default"]["CONN_MAX_AGE"]


def test_the_dev_server_holds_no_connection_between_requests():
    assert _age("config.settings.dev") == 0


def test_production_and_the_base_settings_keep_connections_for_a_minute():
    assert _age("config.settings.base") == 60
    # prod.py needs its secrets to import, so check that it does not change the base value
    prod = (settings.BASE_DIR / "config" / "settings" / "prod.py").read_text()
    assert "CONN_MAX_AGE" not in prod
