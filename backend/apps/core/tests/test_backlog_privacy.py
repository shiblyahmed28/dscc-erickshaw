"""Backlog fixes of 2026-12-23: every NID key is sealed in the audit trail, and no cache keeps an
answer to a signed-in caller."""

from django.http import HttpResponse
from django.test import RequestFactory

from apps.core import audit
from apps.core.middleware import NoStoreMiddleware

NID = "1990123456789"  # invented


def test_keys_ending_in_nid_are_sealed_and_opened_again():
    sealed = audit._protect(
        {"owner_nid": NID, "nid": int(NID), "has_nid": True, "n": [{"nid": ""}]}
    )
    assert NID not in str(sealed)
    assert sealed["has_nid"] is True
    opened = audit.open_sealed(sealed)
    assert opened["owner_nid"] == NID and opened["nid"] == NID


def test_a_signed_in_answer_is_not_stored():
    def call(path: str, signed: bool = True) -> HttpResponse:
        middleware = NoStoreMiddleware(lambda request: HttpResponse("{}"))
        headers = {"Authorization": "Bearer x"} if signed else {}
        return middleware(RequestFactory().get(path, headers=headers))

    signed_in = call("/api/v1/person/persons/")
    assert signed_in["Cache-Control"] == "private, no-store"
    assert not call("/api/v1/public/homepage/", signed=False).has_header("Cache-Control")
    assert not call("/static/x.css").has_header("Cache-Control")
