"""Re-exports the account-type permissions (they live in core to respect the layering)."""

from apps.core.permissions import IsCitizenUser, IsStaffUser

__all__ = ["IsCitizenUser", "IsStaffUser"]
