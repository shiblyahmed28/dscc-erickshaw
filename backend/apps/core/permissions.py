"""Permission classes shared by all apps.

They live in ``core`` (the lowest layer, docs/ARCHITECTURE.md §2) so ``core`` never imports from
``iam``. ``IsStaffUser``/``IsCitizenUser`` only read ``user.user_type``. ``HasPermission`` asks a
checker that ``iam`` registers at start-up (``register_checker``); with no checker registered every
request is denied (fail closed). ``apps.iam.permissions`` re-exports all of them.
"""

import logging
from collections.abc import Callable
from typing import Any

from rest_framework.permissions import BasePermission

logger = logging.getLogger(__name__)

Checker = Callable[[Any, str], bool]
_checker: Checker | None = None


def register_checker(checker: Checker | None) -> None:
    """Install (or, with ``None``, remove) the "does this user hold this code?" function."""
    global _checker
    _checker = checker


STAFF = "STAFF"
CITIZEN = "CITIZEN"


def is_staff_user(user: Any) -> bool:
    return bool(user and user.is_authenticated and getattr(user, "user_type", None) == STAFF)


class IsStaffUser(BasePermission):
    """Authenticated STAFF account (Officer Portal / Field app)."""

    def has_permission(self, request: Any, view: Any) -> bool:
        return is_staff_user(request.user)


class IsCitizenUser(BasePermission):
    """Authenticated CITIZEN account (Citizen Portal)."""

    def has_permission(self, request: Any, view: Any) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and getattr(user, "user_type", None) == CITIZEN)


def user_has_permission(user: Any, code: str) -> bool:
    """True for an active staff user holding ``code`` (no checker registered: always False)."""
    if _checker is None or not is_staff_user(user):
        return False
    return _checker(user, code)


def permission_code_for(view: Any, request: Any) -> str | None:
    """The code a request needs: ``permission_map[action]`` (viewsets), ``permission_map[method]``
    (plain API views) or ``required_permission``. ``None`` when nothing is declared."""
    mapping = getattr(view, "permission_map", None) or {}
    keys = [getattr(view, "action", None), request.method.lower()]
    for key in keys:
        if key and key in mapping:
            return str(mapping[key])
    required = getattr(view, "required_permission", None)
    return str(required) if required else None


class HasPermission(BasePermission):
    """Fail-closed RBAC check (docs/RBAC.md §6). Views declare ``permission_map`` or
    ``required_permission``; a missing declaration denies the request and logs a warning."""

    def has_permission(self, request: Any, view: Any) -> bool:
        if not is_staff_user(request.user):
            return False
        code = permission_code_for(view, request)
        if code is None:
            logger.warning(
                "No permission declared for %s (%s): denied", type(view).__name__, request.method
            )
            return False
        return user_has_permission(request.user, code)
