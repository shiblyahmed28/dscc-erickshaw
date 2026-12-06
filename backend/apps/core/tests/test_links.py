from django.test import override_settings

from apps.core import links


@override_settings(PUBLIC_BASE_URL="http://a.test", CITIZEN_BASE_URL="", OFFICER_BASE_URL="")
def test_one_origin_when_the_portal_urls_are_not_set():
    assert links.citizen_base() == links.officer_base() == "http://a.test"
    assert links.allowed_origins() == ["http://a.test"]


@override_settings(
    PUBLIC_BASE_URL="http://a.test/",
    CITIZEN_BASE_URL="http://a.test:8080/",
    OFFICER_BASE_URL="http://a.test:8090",
)
def test_each_path_goes_to_its_own_portal():
    assert links.portal_base("/officer/applications") == "http://a.test:8090"
    assert links.portal_base("/q/tok") == "http://a.test:8090"
    assert links.portal_base("/field/") == "http://a.test:8090"
    assert links.portal_base("/citizen/dues") == "http://a.test:8080"
    # The receipt page is a page of the citizen SPA, so it belongs to the citizen origin
    # (X9.1 H.4 (3), ADR-X73). It used to be the public one, which sent the QR of every
    # receipt to a URL nginx does not serve.
    assert links.portal_base("/receipt/x") == "http://a.test:8080"
    assert links.allowed_origins() == ["http://a.test", "http://a.test:8080", "http://a.test:8090"]


@override_settings(OFFICER_BASE_URL="http://o.test:8090")
def test_qr_links_and_setup_redirects_use_the_officer_origin():
    from apps.fleet.qr import qr_url

    assert qr_url("tok").startswith("http://o.test:8090/q/")
