"""Sign-in of the app (ADR-RD-01): ``Authorization: Bearer <ride token>``, read only by the ride
endpoints. A portal's token means nothing here, and a ride token means nothing anywhere else: it
is signed with another key for another audience."""

from typing import Any

from django.conf import settings
from django.utils.module_loading import import_string
from rest_framework.authentication import BaseAuthentication, get_authorization_header
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import BasePermission

from . import tokens
from .account_models import RideAccount


class RideUser:
    """What ``request.user`` is inside the ride API: the account, and never a portal user."""

    is_authenticated = True
    is_anonymous = False
    is_active = True

    def __init__(self, account: RideAccount) -> None:
        self.account = account
        self.ride_account_id = account.pk
        self.pk = account.pk  # the throttle counts by it


class RideTokenAuthentication(BaseAuthentication):
    def authenticate(self, request: Any) -> tuple[RideUser, None] | None:
        parts = get_authorization_header(request).split()
        if len(parts) != 2 or parts[0].lower() != b"bearer":
            return None
        try:
            account = tokens.account_of(parts[1].decode("ascii"))
        except tokens.TokenInvalid, UnicodeDecodeError:
            raise AuthenticationFailed() from None
        return RideUser(account), None

    def authenticate_header(self, request: Any) -> str:
        return 'Bearer realm="ride"'


class RideAuthMixin:
    """The ride endpoints read the ride token only, never a portal's (spec §3.1)."""

    def get_authenticators(self) -> list[Any]:
        return [import_string(settings.RIDE_AUTHENTICATION_CLASS)()]


class HasRideAccount(BasePermission):
    def has_permission(self, request: Any, view: Any) -> bool:
        return getattr(request.user, "ride_account_id", None) is not None
