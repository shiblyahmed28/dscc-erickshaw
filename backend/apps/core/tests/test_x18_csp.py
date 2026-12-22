"""X18 (G-009): the Content-Security-Policy of the three web apps is a master setting, off by
default only in the sense that it **reports** and does not block."""

import pytest
from django.test import Client

from apps.core import csp, settings_store

pytestmark = pytest.mark.django_db


def _set(mode: str) -> None:
    settings_store.save_current("SECURITY_CSP_MODE", mode, group="system")


def test_the_default_mode_reports_and_does_not_block():
    assert csp.mode() == "REPORT_ONLY"
    sent = csp.headers()
    assert sent["X-CSP-Report"] and sent["X-CSP-Enforce"] == ""


def test_the_administrator_can_enforce_or_switch_it_off():
    _set("ENFORCE")
    assert csp.headers()["X-CSP-Enforce"] and csp.headers()["X-CSP-Report"] == ""
    _set("OFF")
    assert csp.headers() == {"X-CSP-Enforce": "", "X-CSP-Report": ""}


def test_the_policy_allows_no_inline_script_and_no_eval_and_names_the_report_path():
    text = csp.policy()
    script = next(p for p in text.split("; ") if p.startswith("script-src"))
    assert script == "script-src 'self'"
    assert "unsafe-eval" not in text and "object-src 'none'" in text
    assert csp.REPORT_PATH in text and "frame-ancestors 'self'" in text


def test_nginx_gets_the_headers_from_the_endpoint():
    answer = Client().get("/api/v1/core/csp-headers/")
    assert answer.status_code == 204
    assert answer["X-CSP-Report"].startswith("default-src 'self'")


def test_a_browser_report_is_logged_without_the_query_string(caplog):
    body = (
        '{"csp-report": {"effective-directive": "img-src", "blocked-uri": '
        '"https://evil.example/x.png?nid=123", "document-uri": "https://a.example/officer/?q=1"}}'
    )
    with caplog.at_level("WARNING"):
        answer = Client().post(
            "/api/v1/core/csp-report/", body, content_type="application/csp-report"
        )
    assert answer.status_code == 204
    text = caplog.text
    assert "img-src" in text and "https://evil.example" in text and "nid=123" not in text


def test_a_broken_report_is_ignored():
    client = Client()
    for body in ("not json", "[]", '{"csp-report": 5}', "x" * 20000):
        assert (
            client.post(
                "/api/v1/core/csp-report/", body, content_type="application/csp-report"
            ).status_code
            == 204
        )
