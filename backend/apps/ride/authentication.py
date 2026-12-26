"""Who may call the app's own endpoints. The ride account and its token come in RD1.2 (ADR-RD-01):
until then ``RIDE_AUTHENTICATION_CLASS`` is empty and nobody is signed in, so every call that needs
an account is refused. Tests put a fake class there."""

from typing import Any

from django.conf import settings
from django.utils.module_loading import import_string
from rest_framework.permissions import BasePermission


class RideAuthMixin:
    """The ride endpoints read the ride token only, never a portal's (spec §3.1)."""

    def get_authenticators(self) -> list[Any]:
        path = str(getattr(settings, "RIDE_AUTHENTICATION_CLASS", "") or "")
        return [import_string(path)()] if path else []


class HasRideAccount(BasePermission):
    def has_permission(self, request: Any, view: Any) -> bool:
        return getattr(request.user, "ride_account_id", None) is not None
