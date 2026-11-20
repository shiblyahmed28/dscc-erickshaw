import pytest

ENVELOPE_KEYS = {"type", "code", "message_bn", "message_en", "request_id"}


@pytest.fixture(autouse=True)
def _urls(settings):
    settings.ROOT_URLCONF = "apps.core.tests.urls_test"


def test_404_envelope_has_request_id(api_client):
    resp = api_client.get("/api/v1/does-not-exist/", HTTP_X_REQUEST_ID="rid-404")
    body = resp.json()
    assert resp.status_code == 404
    assert set(body) >= ENVELOPE_KEYS
    assert body["type"] == "not_found" and body["code"] == "not_found"
    assert body["request_id"] == "rid-404" == resp["X-Request-ID"]
    assert body["message_bn"] and body["message_en"]


def test_400_validation_envelope(api_client):
    resp = api_client.post("/t/validate/", {}, format="json")
    body = resp.json()
    assert resp.status_code == 400
    assert body["type"] == "validation"
    assert "name" in body["errors"]
    assert set(body) >= ENVELOPE_KEYS


def test_403_envelope(api_client):
    resp = api_client.get("/t/forbidden/")
    assert resp.status_code == 403
    assert resp.json()["type"] == "permission"
    assert resp.json()["code"] == "permission_denied"


def test_401_for_anonymous_on_protected_view(api_client):
    # The default permission is IsAuthenticated but no protected API exists yet in P0.2,
    # so exercise the handler directly.
    from rest_framework.exceptions import NotAuthenticated

    from apps.core.exceptions import api_exception_handler

    resp = api_exception_handler(NotAuthenticated(), {})
    assert resp is not None
    assert resp.status_code == 401
    assert resp.data["type"] == "permission" and resp.data["code"] == "not_authenticated"


def test_500_envelope_hides_details(api_client, settings):
    settings.DEBUG = False
    api_client.raise_request_exception = False
    resp = api_client.get("/t/boom/")
    body = resp.json()
    assert resp.status_code == 500
    assert body["type"] == "server"
    assert "secret internal detail" not in resp.content.decode()
    assert "request_id" in body


def test_business_rule_error_is_422_with_bilingual_messages_and_data(api_client):
    resp = api_client.get("/t/rule/", HTTP_X_REQUEST_ID="rid-422")
    body = resp.json()
    assert resp.status_code == 422
    assert body["type"] == "business_rule" and body["code"] == "NID_LIMIT_EXCEEDED"
    assert body["message_bn"] == "বাংলা বার্তা" and body["message_en"] == "English message"
    assert body["data"] == {"limit": 5, "current": 5}
    assert body["request_id"] == "rid-422"


def test_business_rule_error_by_catalogue_code(api_client):
    body = api_client.get("/t/rule-by-code/").json()
    assert body["code"] == "FILE_TOO_LARGE"
    assert "5" in body["message_en"] and "৫" in body["message_bn"]
    assert "data" not in body  # only present when provided


def test_conflict_error_is_409(api_client):
    resp = api_client.get("/t/conflict/")
    assert resp.status_code == 409
    assert resp.json()["type"] == "conflict" and resp.json()["code"] == "STATE_CONFLICT"
