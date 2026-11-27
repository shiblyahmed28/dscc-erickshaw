"""Enforcement selectors (W10.1): read-only helpers with division scoping."""

from typing import Any

from apps.iam.scoping import scope_queryset

from .models import EnfCase


def case_queryset() -> Any:
    return EnfCase.objects.select_related(
        "offence_type", "police_division", "fine_invoice", "filed_by"
    ).prefetch_related("evidence__file")


def scoped_cases(user: Any, permission: str = "case.manage") -> Any:
    """Cases the user may see through ``permission``, narrowed by POLICE_DIVISION scope."""
    return scope_queryset(
        case_queryset(), user, permission, scope_paths={"POLICE_DIVISION": "police_division_id"}
    )
