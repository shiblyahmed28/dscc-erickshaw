"""X10.6: the system served under a path of somebody else's domain, behind their proxy."""

from urllib.parse import urlsplit

import time_machine

from apps.core import audit, storage


@time_machine.travel("2026-12-09 10:00:00+06:00", tick=False)
def test_a_download_link_is_signed_for_the_path_the_file_store_receives(settings):
    settings.S3_PUBLIC_ENDPOINT = "https://example.org"
    plain, _ = storage.presign_get("core/a.pdf", "a.pdf")
    settings.S3_PUBLIC_ENDPOINT = "https://example.org/erickshaw"
    prefixed, _ = storage.presign_get("core/a.pdf", "a.pdf")
    before, after = urlsplit(plain), urlsplit(prefixed)
    assert after.netloc == "example.org"
    assert after.path == "/erickshaw" + before.path
    # the same signature: the prefix is stripped before the store checks it
    assert after.query == before.query


def test_the_visitor_is_found_behind_two_proxies(settings):
    meta = {"REMOTE_ADDR": "172.18.0.9", "HTTP_X_FORWARDED_FOR": "203.0.113.7, 172.18.0.1"}
    settings.TRUSTED_PROXY_COUNT = 2
    assert audit.client_ip(meta) == "203.0.113.7"


def test_the_throttles_trust_as_many_proxies_as_the_audit_log(settings):
    assert settings.REST_FRAMEWORK["NUM_PROXIES"] == settings.TRUSTED_PROXY_COUNT
