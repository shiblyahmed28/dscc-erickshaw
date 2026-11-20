"""API error envelope (docs/API.md §1)."""

import logging
from typing import Any

from django.conf import settings
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions as drf
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from .messages import MESSAGES, message_pair
from .middleware import get_request_id

logger = logging.getLogger(__name__)


def envelope(*, type_: str, code: str, errors: dict[str, Any] | None = None) -> dict[str, Any]:
    bn, en = message_pair(code)
    body: dict[str, Any] = {
        "type": type_,
        "code": code,
        "message_bn": bn,
        "message_en": en,
        "request_id": get_request_id(),
    }
    if errors is not None:
        body["errors"] = errors
    return body


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    if isinstance(exc, Http404):
        exc = drf.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = drf.PermissionDenied()

    response = drf_exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API exception", exc_info=exc)
        body = envelope(type_="server", code="server_error")
        if settings.DEBUG:
            body["detail"] = repr(exc)
        return Response(body, status=500)

    if isinstance(exc, drf.ValidationError):
        detail = exc.detail
        errors: dict[str, Any] = (
            {str(k): v for k, v in detail.items()}
            if isinstance(detail, dict)
            else {"non_field_errors": detail}
        )
        body = envelope(type_="validation", code="validation", errors=errors)
    elif isinstance(exc, drf.NotAuthenticated):
        body = envelope(type_="permission", code="not_authenticated")
    elif isinstance(exc, drf.AuthenticationFailed):
        body = envelope(type_="permission", code="authentication_failed")
    elif isinstance(exc, drf.PermissionDenied):
        code = str(exc.get_codes())
        body = envelope(type_="permission", code=code if code in MESSAGES else "permission_denied")
    elif isinstance(exc, drf.NotFound):
        body = envelope(type_="not_found", code="not_found")
    elif isinstance(exc, drf.MethodNotAllowed):
        body = envelope(type_="validation", code="method_not_allowed")
    elif response.status_code == 503:
        body = envelope(type_="server", code="service_unavailable")
    elif isinstance(exc, drf.Throttled):
        body = envelope(type_="validation", code="throttled")
    else:
        body = envelope(type_="validation", code="validation")
    response.data = body
    return response
