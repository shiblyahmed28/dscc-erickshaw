from rest_framework import status
from rest_framework.exceptions import APIException, PermissionDenied


class AccountNotProvisioned(PermissionDenied):
    default_code = "account_not_provisioned"
    default_detail = "Account is not provisioned."


class AccountDisabled(PermissionDenied):
    default_code = "account_disabled"
    default_detail = "Account is disabled."


class AccountTypeMismatch(PermissionDenied):
    default_code = "account_type_mismatch"
    default_detail = "Account type does not match this portal."


class WrongAppRole(AccountTypeMismatch):
    """The mobile app: a staff account signed in as a citizen, or the reverse."""

    default_code = "WRONG_APP_ROLE"
    default_detail = "This account belongs to the other side of the app."


class ServiceUnavailable(APIException):
    """Maps to 503 in the error envelope (no internals leaked)."""

    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_code = "service_unavailable"
    default_detail = "Service unavailable."
