"""Re-exports the shared permission classes (they live in core to respect the layering)."""

from apps.core.permissions import HasPermission, IsCitizenUser, IsStaffUser, user_has_permission

__all__ = ["HasPermission", "IsCitizenUser", "IsStaffUser", "user_has_permission"]
