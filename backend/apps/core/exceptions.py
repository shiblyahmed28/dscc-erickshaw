"""API error envelope (docs/API.md §1)."""

import logging
from typing import Any

from django.conf import settings
from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import DataError
from django.http import Http404
from rest_framework import exceptions as drf
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from .messages import MESSAGES, message_pair
from .middleware import get_request_id

logger = logging.getLogger(__name__)


class BusinessRuleError(drf.APIException):
    """A business rule refused the operation (HTTP 422, envelope type ``business_rule``).

    ``BusinessRuleError(code, message_bn, message_en, data=...)``; raise by catalogue code with
    ``BusinessRuleError.from_code("FILE_TOO_LARGE", max_mb=5)`` (core/messages.py).
    """

    status_code = 422
    envelope_type = "business_rule"
    default_code = "business_rule"

    def __init__(
        self,
        code: str,
        message_bn: str,
        message_en: str,
        *,
        status: int | None = None,
        data: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(detail=message_en, code=code)
        if status is not None:
            self.status_code = status
        self.code = code
        self.message_bn = message_bn
        self.message_en = message_en
        self.data = data

    @classmethod
    def from_code(
        cls,
        code: str,
        /,
        *,
        data: dict[str, Any] | None = None,
        status: int | None = None,
        **fmt: object,
    ) -> BusinessRuleError:
        bn, en = message_pair(code, **fmt)
        return cls(code, bn, en, data=data, status=status)


class ConflictError(BusinessRuleError):
    """The request conflicts with the current state (HTTP 409, envelope type ``conflict``)."""

    status_code = 409
    envelope_type = "conflict"
    default_code = "conflict"


def envelope(
    *,
    type_: str,
    code: str,
    errors: dict[str, Any] | None = None,
    messages: tuple[str, str] | None = None,
    data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    bn, en = messages or message_pair(code)
    body: dict[str, Any] = {
        "type": type_,
        "code": code,
        "message_bn": bn,
        "message_en": en,
        "request_id": get_request_id(),
    }
    if errors is not None:
        body["errors"] = errors
    if data is not None:
        body["data"] = data
    return body


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    if isinstance(exc, Http404):
        exc = drf.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = drf.PermissionDenied()
    elif isinstance(exc, DjangoValidationError | DataError):
        # X18-T6 (B-011): a value the database cannot take (a bad id or date in a filter, a number
        # out of range, a NUL byte) is the caller's mistake, not a server fault. The value is not
        # echoed.
        logger.warning("Rejected a value the database cannot take: %s", type(exc).__name__)
        exc = drf.ValidationError({"non_field_errors": ["invalid_value"]})

    response = drf_exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API exception", exc_info=exc)
        body = envelope(type_="server", code="server_error")
        if settings.DEBUG:
            body["detail"] = repr(exc)
        return Response(body, status=500)

    if isinstance(exc, BusinessRuleError):
        body = envelope(
            type_=exc.envelope_type,
            code=exc.code,
            messages=(exc.message_bn, exc.message_en),
            data=exc.data,
        )
    elif isinstance(exc, drf.ValidationError):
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
