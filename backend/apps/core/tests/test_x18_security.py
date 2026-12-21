"""X18 §4.4: security checks that stay in the suite.

Uploads (a script inside an SVG, HTML named as a picture, a path-traversal name), the production
settings for cookies, HSTS and CORS, the and a floor
under the Django version (the audit of 2026-12-21 found seven fixed CVEs in 5.2.19)."""

import re
from pathlib import Path

import django
import pytest
from django.conf import settings

from apps.core.models import File
from apps.core.tests.test_files import (  # noqa: F401  (fixtures and helpers)
    PNG,
    client_for,
    post,
    s3,
    staff,
    upload,
)

pytestmark = pytest.mark.django_db

SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(document.cookie)</script></svg>'
HTML = b"<html><body><script>fetch('/api/v1/')</script></body></html>"


@pytest.mark.parametrize("name", ["logo.svg", "logo.png", "logo.jpg", "logo"])
def test_an_svg_with_a_script_is_never_stored(s3, staff, name):  # noqa: F811
    resp = post(client_for(staff), content=SVG, name=name)
    assert resp.status_code == 422 and resp.json()["code"] == "FILE_TYPE_NOT_ALLOWED"
    assert not s3.objects and not File.objects.exists()


@pytest.mark.parametrize("name", ["photo.jpg", "scan.pdf", "page.html", "photo.png"])
def test_html_named_as_a_picture_or_a_scan_is_never_stored(s3, staff, name):  # noqa: F811
    resp = post(client_for(staff), content=HTML, name=name)
    assert resp.status_code == 422 and resp.json()["code"] == "FILE_TYPE_NOT_ALLOWED"
    assert not s3.objects and not File.objects.exists()


@pytest.mark.parametrize(
    "name",
    ["../../etc/passwd.png", "..\\..\\windows\\evil.png", "a/b/../../c.png", "%2e%2e%2fx.png"],
)
def test_a_traversal_file_name_is_a_label_and_never_part_of_the_stored_key(
    s3,  # noqa: F811
    staff,  # noqa: F811
    name,
):
    record = upload(PNG, name=name, actor=staff)
    assert ".." not in record.original_name and "/" not in record.original_name
    assert "\\" not in record.original_name
    key = record.object_key
    assert ".." not in key and "etc" not in key and "evil" not in key
    assert all(k == key for k in s3.objects)


def test_a_name_with_a_nul_byte_or_control_characters_is_cleaned(s3, staff):  # noqa: F811
    record = upload(PNG, name="x\u0000\r\n.png", actor=staff)
    assert not any(ord(c) < 32 for c in record.original_name)


def test_the_django_in_use_is_past_the_seven_cves_pip_audit_found_in_5_2_19():
    """B-010. The audit named 5.2.20 as the first fixed version of the 5.2 line."""
    assert django.VERSION[:2] != (5, 2) or django.VERSION[:3] >= (5, 2, 20), django.get_version()
    pinned = re.search(
        r"^Django==([\d.]+)", (Path(settings.BASE_DIR) / "requirements/base.txt").read_text(), re.M
    )
    assert pinned and tuple(int(p) for p in pinned[1].split(".")) >= (5, 2, 20), pinned


def _prod_settings() -> str:
    return (Path(settings.BASE_DIR) / "config/settings/prod.py").read_text(encoding="utf-8")


def test_production_cookies_are_secure_hsts_is_on_and_cors_starts_empty():
    text = _prod_settings()
    assert 'env.bool("DJANGO_SECURE_COOKIES", default=True)' in text
    assert "CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE" in text
    assert "SECURE_HSTS_SECONDS = 31536000" in text
    assert "SECURE_CONTENT_TYPE_NOSNIFF = True" in text
    assert 'env.bool("DJANGO_SECURE_SSL_REDIRECT", default=True)' in text
    assert 'env.list("DJANGO_CORS_ALLOWED_ORIGINS", default=[])' in text
    assert settings.CORS_ALLOWED_ORIGINS is not None
    assert "*" not in settings.CORS_ALLOWED_ORIGINS
    assert getattr(settings, "CORS_ALLOW_ALL_ORIGINS", False) is False
