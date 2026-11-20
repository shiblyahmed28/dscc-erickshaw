"""Coarse account-type permissions. Fine-grained RBAC (`HasPermission`) arrives in P1.2."""

from typing import Any

from rest_framework.permissions import BasePermission

from .enums import UserType


class IsStaffUser(BasePermission):
    """Authenticated STAFF account (Officer Portal / Field app)."""

    def has_permission(self, request: Any, view: Any) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.user_type == UserType.STAFF)


class IsCitizenUser(BasePermission):
    """Authenticated CITIZEN account (Citizen Portal)."""

    def has_permission(self, request: Any, view: Any) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.user_type == UserType.CITIZEN)
