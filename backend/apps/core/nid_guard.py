"""Rule 2 (X2.1, X10.3 audit): a NID never travels in a URL. Every list on the API takes its search
text as ``?q=`` (or ``?search=``); a full NID typed into one of those boxes would sit in the
address, the access log and the browser history. This middleware refuses such a request for the
whole API with ``SEARCH_NID_USE_POST`` and never echoes the value. A NID search goes in a POST body
(``POST /search/``, ``POST /persons/lookup/``, the counter search)."""

from collections.abc import Callable

from django.http import HttpRequest, HttpResponse, JsonResponse

from . import pii

SEARCH_PARAMS = ("q", "search")
NID_PARAMS = {"nid", "nid_number", "national_id"}
# Its own, older guard answers ``NID_IN_QUERY`` (400) and lets a mobile of NID length through.
OWN_GUARD = ("/api/v1/iam/citizen-accounts/",)


def looks_like_nid(value: str) -> bool:
    digits = pii.normalise_nid(value)
    return digits.isascii() and digits.isdigit() and len(digits) in pii.NID_LENGTHS


class NidInQueryMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if self._refused(request):
            from .exceptions import envelope

            body = envelope(type_="business_rule", code="SEARCH_NID_USE_POST")
            return JsonResponse(body, status=422)
        return self.get_response(request)

    @staticmethod
    def _refused(request: HttpRequest) -> bool:
        path = request.path
        if not path.startswith("/api/") or path.startswith(OWN_GUARD) or not request.GET:
            return False
        if any(key.lower() in NID_PARAMS for key in request.GET):
            return True
        return any(
            looks_like_nid(value) for name in SEARCH_PARAMS for value in request.GET.getlist(name)
        )
