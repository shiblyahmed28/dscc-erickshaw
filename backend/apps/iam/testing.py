"""Helpers for tests that create users with roles (W1.1): a role of one organisation kind can
only be held by a user of an organisation of that kind, so test users are put into the right
organisation. Not used by production code."""

from typing import Any

from .models import Organisation, Role, organisation_of_kind


def organisation_for_role(role: Role | str) -> Organisation:
    """The organisation a user holding ``role`` belongs to: DSCC (also for SYSTEM roles), Police,
    or one shared sample manufacturer."""
    if isinstance(role, str):
        role = Role.objects.get(code=role)
    kind = role.organisation_kind
    if kind == "POLICE":
        return organisation_of_kind("POLICE")
    if kind == "MANUFACTURER":
        org, _ = Organisation.objects.get_or_create(
            code="MFR-TEST",
            defaults={"kind": "MANUFACTURER", "name_bn": "পরীক্ষা", "name_en": "Test maker"},
        )
        return org
    return organisation_of_kind("DSCC")


def user_kwargs_for_role(role: Role | str, **kw: Any) -> dict[str, Any]:
    """``kw`` plus the right ``organisation`` for ``role`` (unless one was given)."""
    kw.setdefault("organisation", organisation_for_role(role))
    return kw
