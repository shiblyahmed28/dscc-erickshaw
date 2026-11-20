"""Coarse account-type permissions shared by all apps. Fine-grained RBAC (`HasPermission`) is P1.2.

They live in ``core`` (the lowest layer, docs/ARCHITECTURE.md §2) and only read ``user.user_type``,
so ``core`` never imports from ``iam``; ``apps.iam.permissions`` re-exports them.
"""

from typing import Any

from rest_framework.permissions import BasePermission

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
