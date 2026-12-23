"""Request-ID middleware: reads X-Request-ID or generates a UUID4; echoed in the response."""

import contextvars
import uuid
from collections.abc import Callable

from django.http import HttpRequest, HttpResponse

request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="")
HEADER = "X-Request-ID"


def get_request_id() -> str:
    return request_id_var.get()


def _clean(value: str | None) -> str | None:
    """Accept only short printable ids (no log/header injection)."""
    if value and len(value) <= 64 and value.isascii() and value.isprintable() and " " not in value:
        return value
    return None


class RequestIdMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        rid = _clean(request.headers.get(HEADER)) or str(uuid.uuid4())
        request.request_id = rid  # type: ignore[attr-defined]
        token = request_id_var.set(rid)
        try:
            response = self.get_response(request)
        finally:
            request_id_var.reset(token)
        response[HEADER] = rid
        return response


class NoStoreMiddleware:
    """An answer to a signed-in caller can carry a NID, a phone number or an address: no browser or
    proxy may keep it (AGENTS.md rule 2). A view that sets its own ``Cache-Control`` keeps it."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        response = self.get_response(request)
        if (
            request.path.startswith("/api/")
            and "Authorization" in request.headers
            and not response.has_header("Cache-Control")
        ):
            response["Cache-Control"] = "private, no-store"
        return response
