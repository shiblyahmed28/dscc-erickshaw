"""Roles and their permissions (docs/RBAC.md §4). Every change is audited as CONFIG_CHANGE."""

import re
from dataclasses import dataclass
from typing import Any

from django.apps import apps as django_apps
from django.db import transaction

from apps.core import audit
from apps.core.enums import AuditAction
from apps.core.exceptions import BusinessRuleError, ConflictError

from .. import selectors
from ..enums import ScopeType
from ..models import Permission, Role, RolePermission, User, UserRole, organisation_kind_of
from ..registry import RETIRED_ROLES
from . import _common as c

CODE_RE = re.compile(r"^[a-z][a-z0-9_]{2,49}$")
ROLE_AUDIT_FIELDS = (
    "code",
    "name_bn",
    "name_en",
    "description_bn",
    "description_en",
    "rank",
    "is_system",
    "is_active",
    "organisation_kind",
    "is_org_admin",
    "default_scope_type",
    "default_scope_ids",
)


@dataclass(frozen=True)
class PermissionDiff:
    added: list[str]
    removed: list[str]


def role_permission_codes(role: Role) -> list[str]:
    return sorted(role.role_permissions.values_list("permission__code", flat=True))


def _snapshot(role: Role) -> dict[str, Any]:
    return {**audit.snapshot(role, ROLE_AUDIT_FIELDS), "permissions": role_permission_codes(role)}


def _active_permissions(codes: list[str]) -> dict[str, Permission]:
    found = {p.code: p for p in Permission.objects.filter(code__in=codes, is_active=True)}
    missing = sorted(set(codes) - set(found))
    if missing:
        raise BusinessRuleError.from_code("PERMISSION_UNKNOWN", data={"codes": missing})
    return found


def _replace_permissions(role: Role, wanted: dict[str, Permission]) -> PermissionDiff:
    have = {rp.permission.code: rp for rp in role.role_permissions.select_related("permission")}
    add = sorted(set(wanted) - set(have))
    remove = sorted(set(have) - set(wanted))
    RolePermission.objects.bulk_create(
        [RolePermission(role=role, permission=wanted[k]) for k in add]
    )
    if remove:
        role.role_permissions.filter(permission__code__in=remove).delete()
    return PermissionDiff(added=add, removed=remove)


def create_role(
    *,
    actor: User,
    code: str,
    name_bn: str,
    name_en: str,
    description_bn: str = "",
    description_en: str = "",
    rank: int = 0,
    copy_from_id: Any = None,
    permission_codes: list[str] | None = None,
    organisation_kind: str | None = None,
    default_scope_type: str = ScopeType.ALL,
    default_scope_ids: list[Any] | None = None,
) -> Role:
    # W1.1: a custom role belongs to the creator's organisation kind (only the super admin picks)
    if c.is_system_owner(actor):
        kind = organisation_kind or "DSCC"
    else:
        kind = organisation_kind_of(actor) or ""
        # manufacturer roles are shared by all manufacturers: only the super admin creates them
        if kind not in ("DSCC", "POLICE") or organisation_kind not in (None, kind):
            raise c.org_forbidden()
    if kind not in ("DSCC", "POLICE", "MANUFACTURER", "COMMITTEE", "SYSTEM"):
        raise BusinessRuleError.from_code("ROLE_KIND_MISMATCH")
    if not CODE_RE.match(code):
        raise BusinessRuleError.from_code("ROLE_CODE_INVALID")
    if code in RETIRED_ROLES:
        raise ConflictError.from_code("ROLE_RETIRED")
    if Role.objects.filter(code=code).exists():
        raise ConflictError.from_code("ROLE_CODE_EXISTS")
    codes = list(permission_codes or [])
    if copy_from_id is not None:
        source = Role.objects.filter(pk=copy_from_id).first()
        if source is None:
            raise BusinessRuleError.from_code("ROLE_NOT_FOUND")
        c.assert_can_see_role(actor, source)  # copy only what you may see
        if permission_codes is None:
            # X10.1: only a copy without a list of its own takes the source's permissions; a list
            # sent with it is the copy as edited (a right unticked after copying stays off)
            codes = role_permission_codes(source)
    wanted = _active_permissions(codes)
    c.assert_permission_ceiling(actor, codes)
    scope_ids = [str(i) for i in (default_scope_ids or [])]
    c.validate_scope(default_scope_type, scope_ids)
    with transaction.atomic():
        role = Role(
            code=code,
            name_bn=name_bn,
            name_en=name_en,
            description_bn=description_bn,
            description_en=description_en,
            rank=rank,
            is_system=False,
            organisation_kind=kind,
            default_scope_type=default_scope_type,
            default_scope_ids=scope_ids,
        )
        role.stamp(actor)
        role.save()
        _replace_permissions(role, wanted)
        c.bump_all()
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="iam.role",
            entity_id=role.pk,
            after={**_snapshot(role), "copied_from": str(copy_from_id) if copy_from_id else None},
        )
    return role


def _has_work(role: Role) -> bool:
    """An approval chain in use, or an open task, waits for this role: with the role switched off
    nobody could decide it. (``get_model``: the workflow app stands above this one.)"""
    step = django_apps.get_model("workflow", "ApprovalStep")
    task = django_apps.get_model("workflow", "ApprovalTask")
    return bool(
        step.objects.filter(role=role, policy__is_active=True).exists()
        or task.objects.filter(assignee_role=role, status="PENDING").exists()
    )


def update_role(*, actor: User, role: Role, changes: dict[str, Any]) -> Role:
    allowed = {
        "name_bn",
        "name_en",
        "description_bn",
        "description_en",
        "rank",
        "is_active",
        "default_scope_type",
        "default_scope_ids",
    }
    if set(changes) - allowed:
        raise BusinessRuleError("VALIDATION", "অনুমোদিত নয় এমন ক্ষেত্র।", "Fields not allowed.")
    c.assert_can_manage_role(actor, role)
    if "default_scope_type" in changes or "default_scope_ids" in changes:
        changes = dict(changes)
        changes.setdefault("default_scope_type", role.default_scope_type)
        changes["default_scope_ids"] = [
            str(i)
            for i in changes.get(
                "default_scope_ids",
                [] if changes["default_scope_type"] == ScopeType.ALL else role.default_scope_ids,
            )
        ]
        c.validate_scope(changes["default_scope_type"], changes["default_scope_ids"])
    with transaction.atomic():
        role = Role.objects.select_for_update().get(pk=role.pk)
        if role.is_system and "is_active" in changes and changes["is_active"] is not True:
            raise ConflictError.from_code("SYSTEM_ROLE_LOCKED")
        if changes.get("is_active") is False and role.is_active and _has_work(role):
            raise ConflictError.from_code("ROLE_HAS_WORK")
        if role.code in RETIRED_ROLES and changes.get("is_active") is True:
            # X10.1: the Reviewer was merged into the Officer; it never comes back
            raise ConflictError.from_code("ROLE_RETIRED")
        if changes.get("is_active") is True and not role.is_active:
            # switching a role on hands its rights back to every holder
            c.assert_permission_ceiling(actor, role_permission_codes(role))
        before_access = selectors.effective_access(actor)
        before = _snapshot(role)
        for field, value in changes.items():
            setattr(role, field, value)
        role.stamp(actor)
        role.save()
        c.bump_all()
        c.assert_no_self_lockout(actor, before_access)
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="iam.role",
            entity_id=role.pk,
            before=before,
            after=_snapshot(role),
        )
    return role


def delete_role(*, actor: User, role: Role) -> None:
    """Only a custom role that was never assigned can be removed (assignments are history)."""
    c.assert_can_manage_role(actor, role)
    with transaction.atomic():
        role = Role.objects.select_for_update().get(pk=role.pk)
        if role.is_system:
            raise ConflictError.from_code("SYSTEM_ROLE_LOCKED")
        if UserRole.objects.filter(role=role).exists():
            raise ConflictError.from_code("ROLE_IN_USE")
        before = _snapshot(role)
        pk = role.pk
        role.role_permissions.all().delete()
        role.delete()
        c.bump_all()
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity="iam.role",
            entity_id=pk,
            before=before,
        )


def set_role_permissions(*, actor: User, role: Role, codes: list[str]) -> PermissionDiff:
    """Replace the permissions of a role (full list) and report what changed."""
    c.assert_can_manage_role(actor, role)
    wanted = _active_permissions(list(dict.fromkeys(codes)))
    c.assert_permission_ceiling(actor, codes)
    with transaction.atomic():
        role = Role.objects.select_for_update().get(pk=role.pk)
        if role.code == "super_admin":
            raise ConflictError.from_code("SYSTEM_ROLE_LOCKED")  # always holds every permission
        if role.code in RETIRED_ROLES:
            raise ConflictError.from_code("ROLE_RETIRED")
        before_access = selectors.effective_access(actor)
        before = _snapshot(role)
        diff = _replace_permissions(role, wanted)
        if diff.added or diff.removed:
            c.bump_all()
            c.assert_no_self_lockout(actor, before_access)
            audit.record(
                actor=actor,
                action=AuditAction.CONFIG_CHANGE,
                entity="iam.role",
                entity_id=role.pk,
                before=before,
                after={**_snapshot(role), "added": diff.added, "removed": diff.removed},
            )
    return diff
