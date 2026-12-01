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


def give_counter_rights(user: Any) -> Any:
    """Make ``user`` a counter operator for either payee: ``payment.record_counter`` with
    ``payment.record_dscc`` and ``payment.record_police`` (X2.3: a receipt number marks an invoice
    paid only for someone who may take that money; fitness fees go to the treasury). For test
    fixtures that stand in for the counter."""
    import uuid

    from . import access
    from .models import Permission, RolePermission, UserRole
    from .registry import PERMISSIONS

    known = {p.code: p for p in PERMISSIONS}
    role = Role.objects.create(
        code=f"test_counter_{uuid.uuid4().hex[:8]}", name_bn="কাউন্টার", name_en="Counter"
    )
    for code in ("payment.record_counter", "payment.record_dscc", "payment.record_police"):
        d = known[code]
        perm, _ = Permission.objects.get_or_create(
            code=code,
            defaults={
                "module": d.module,
                "kind": d.kind,
                "name_bn": d.name_bn,
                "name_en": d.name_en,
            },
        )
        RolePermission.objects.create(role=role, permission=perm)
    UserRole.objects.create(user=user, role=role, scope_type="ALL", scope_ids=[])
    access.bump_user_version(user.pk)
    return user
