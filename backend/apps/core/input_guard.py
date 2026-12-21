"""X18-T6 (B-011): a NUL byte in a query string never reaches the database.

PostgreSQL cannot store a NUL byte in text, so a filter such as ``?status=%00`` ended as a server
error. The whole API refuses such a request with the standard ``validation`` envelope (400) and
never echoes the value."""

from collections.abc import Callable
from urllib.parse import unquote

from django.http import HttpRequest, HttpResponse, JsonResponse


class NulByteGuardMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        if request.path.startswith("/api/") and "\x00" in unquote(
            request.META.get("QUERY_STRING", "")
        ):
            from .exceptions import envelope

            return JsonResponse(envelope(type_="validation", code="validation"), status=400)
        return self.get_response(request)
