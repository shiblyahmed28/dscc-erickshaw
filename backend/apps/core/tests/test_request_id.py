import uuid


def test_header_passthrough(api_client):
    resp = api_client.get("/api/v1/health/live/", HTTP_X_REQUEST_ID="abc-123")
    assert resp["X-Request-ID"] == "abc-123"


def test_generated_when_missing(api_client):
    resp = api_client.get("/api/v1/health/live/")
    assert uuid.UUID(resp["X-Request-ID"]).version == 4


def test_unsafe_header_is_replaced(api_client):
    resp = api_client.get("/api/v1/health/live/", HTTP_X_REQUEST_ID="x" * 200)
    assert resp["X-Request-ID"] != "x" * 200
