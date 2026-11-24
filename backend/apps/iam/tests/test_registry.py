import re

from apps.iam.enums import PermissionKind
from apps.iam.registry import (
    DEFAULT_ROLES,
    PERMISSION_CODES,
    PERMISSIONS,
    ROLE_CODES,
    codes_of_kind,
)


def test_codes_are_unique_and_well_formed():
    codes = [p.code for p in PERMISSIONS]
    assert len(codes) == len(set(codes))
    for p in PERMISSIONS:
        assert re.fullmatch(r"[a-z_]+\.[a-z_]+", p.code), p.code
        assert p.kind in PermissionKind.values
        assert p.name_bn.strip() and p.name_en.strip(), p.code
        assert len(p.code) <= 80 and len(p.module) <= 40


def test_page_codes_are_pages_and_vice_versa():
    for p in PERMISSIONS:
        assert (p.kind == PermissionKind.PAGE) == p.code.startswith("page."), p.code


def test_field_and_report_kinds():
    assert codes_of_kind(PermissionKind.FIELD) == {"person.view_full_nid", "person.view_mobile"}
    assert all(c.startswith("report.") for c in codes_of_kind(PermissionKind.REPORT))


def test_twelve_default_staff_roles_with_the_documented_ranks():
    ranks = {r.code: r.rank for r in DEFAULT_ROLES}
    assert ranks == {
        "operator": 10,
        "officer": 20,
        "reviewer": 30,
        "inspector": 30,
        "enforcement_officer": 30,
        "tax_officer": 30,
        "traffic_countersigner": 40,
        "police": 5,
        "approver": 50,
        "auditor": 0,
        "admin": 80,
        "super_admin": 90,
    }
    assert len(ROLE_CODES) == 12 and "citizen" not in ROLE_CODES


def test_default_roles_only_use_registered_codes():
    for role in DEFAULT_ROLES:
        assert role.permissions <= PERMISSION_CODES, role.code


def test_super_admin_has_everything_and_auditor_is_read_only():
    by_code = {r.code: r for r in DEFAULT_ROLES}
    assert by_code["super_admin"].permissions == PERMISSION_CODES
    allowed_actions = {
        "audit.view",
        "gps.view_live",
        "assistant.use",
        "document.view",
        "chassis.view",
        "finance.mushak_view",
    }
    actions = {
        c
        for c in by_code["auditor"].permissions
        if c in codes_of_kind(PermissionKind.ACTION, PermissionKind.FIELD)
    }
    assert actions <= allowed_actions
    assert codes_of_kind(PermissionKind.PAGE) <= by_code["auditor"].permissions


def test_admin_has_no_finance_or_approval_actions():
    admin = next(r for r in DEFAULT_ROLES if r.code == "admin")
    forbidden = {
        "payment.record_counter",
        "payment.reverse",
        "invoice.create",
        "finance.refund_decide",
        "registration.approve_final",
        "approval.act",
    }
    assert not (admin.permissions & forbidden)


def test_documented_default_grants():
    by_code = {r.code: r.permissions for r in DEFAULT_ROLES}
    assert "vehicle.manage" in by_code["officer"] and "vehicle.manage" in by_code["operator"]
    for role in ("admin",):
        assert {"settings.fleet_masters_manage", "data.import", "intercc.manage"} <= by_code[role]
    assert (
        "accident.record" in by_code["officer"]
        and "accident.record" in by_code["enforcement_officer"]
    )
    assert "gps.view_tracks" in by_code["enforcement_officer"]
    assert "assistant.use" not in by_code["operator"]
    assert "file.upload" not in by_code["auditor"]
    assert all("file.upload" in perms for code, perms in by_code.items() if code != "auditor")


def _views(patterns):
    for p in patterns:
        if hasattr(p, "url_patterns"):
            yield from _views(p.url_patterns)
        else:
            cls = getattr(p.callback, "cls", None) or getattr(p.callback, "view_class", None)
            if cls is not None:
                yield cls


def test_every_code_used_by_a_view_is_registered():
    from django.urls import get_resolver

    used: set[str] = set()
    for cls in _views(get_resolver().url_patterns):
        for value in (getattr(cls, "permission_map", None) or {}).values():
            used |= set(value) if isinstance(value, list | tuple) else {str(value)}
        if getattr(cls, "required_permission", None):
            used.add(cls.required_permission)
    assert {"page.users", "user.manage", "audit.view", "file.upload", "settings.geo_manage"} <= used
    assert used - PERMISSION_CODES == set()


def test_every_menu_permission_exists():
    # the officer menu (frontend/src/apps/officer/menu.ts) only uses catalogue codes
    menu = {
        "page.dashboard", "page.zone_dashboard", "page.map", "page.applications", "page.approvals",
        "page.vehicles", "page.owners", "page.drivers", "page.garages", "page.revenue",
        "page.fitness", "page.enforcement", "page.reports", "page.users", "page.roles",
        "page.settings", "page.audit",
    }  # fmt: skip
    assert menu <= PERMISSION_CODES
