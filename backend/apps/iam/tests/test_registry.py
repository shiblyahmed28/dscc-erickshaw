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
        assert re.fullmatch(r"[a-z_]+(\.[a-z_]+)+", p.code), p.code
        assert p.kind in PermissionKind.values
        assert p.name_bn.strip() and p.name_en.strip(), p.code
        assert len(p.code) <= 80 and len(p.module) <= 40


def test_page_codes_are_pages_and_vice_versa():
    for p in PERMISSIONS:
        assert (p.kind == PermissionKind.PAGE) == p.code.startswith("page."), p.code


def test_field_and_report_kinds():
    # X2.1 (ADR-X01): the two masking permissions were the only FIELD ones; none is left
    assert codes_of_kind(PermissionKind.FIELD) == set()
    assert all(c.startswith("report.") for c in codes_of_kind(PermissionKind.REPORT))


def test_default_staff_roles_with_the_documented_ranks_and_kinds():
    ranks = {r.code: r.rank for r in DEFAULT_ROLES}
    assert ranks == {
        "super_admin": 90,
        "dscc_admin": 80,
        "police_admin": 70,
        "manufacturer_admin": 60,
        "cro": 50,
        "police_countersigner": 40,
        "verification_officer": 30,
        "police_inspector": 30,
        "case_officer": 30,
        "finance_officer": 30,
        "officer": 20,
        "collection_desk": 15,
        "data_entry_operator": 10,
        "police_operator": 10,
        "manufacturer_user": 10,
        "police_viewer": 5,
        "report_viewer": 5,
        "auditor": 0,
        "committee_chair": 0,  # X3.4: a committee seat is not seniority
        "committee_member": 0,
    }
    assert len(ROLE_CODES) == 20 and "citizen" not in ROLE_CODES
    kinds = {r.code: r.kind for r in DEFAULT_ROLES}
    assert kinds["super_admin"] == "SYSTEM" and kinds["police_admin"] == "POLICE"
    assert kinds["manufacturer_user"] == "MANUFACTURER" and kinds["cro"] == "DSCC"
    assert {r.code for r in DEFAULT_ROLES if r.is_org_admin} == {
        "dscc_admin",
        "police_admin",
        "manufacturer_admin",
    }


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


def test_dscc_admin_holds_every_permission_but_the_police_and_system_settings():
    """ADR-R-020 (admin does all work) narrowed by W1.2: the Police and System settings are not
    the DSCC administrator's; the super admin holds everything."""
    from apps.iam.registry import DSCC_EXCLUDED

    admin = next(r for r in DEFAULT_ROLES if r.code == "dscc_admin")
    assert admin.permissions == frozenset(PERMISSION_CODES) - DSCC_EXCLUDED
    assert DSCC_EXCLUDED and "settings.system" in DSCC_EXCLUDED
    sup = next(r for r in DEFAULT_ROLES if r.code == "super_admin")
    assert sup.permissions == frozenset(PERMISSION_CODES)


def test_documented_default_grants():
    by_code = {r.code: r.permissions for r in DEFAULT_ROLES}
    assert (
        "vehicle.manage" in by_code["officer"]
        and "vehicle.manage" in by_code["data_entry_operator"]
    )
    for role in ("dscc_admin",):
        assert {"settings.fleet_masters_manage", "data.import", "intercc.manage"} <= by_code[role]
    assert "accident.record" in by_code["officer"] and "accident.record" in by_code["case_officer"]
    assert "gps.view_tracks" in by_code["case_officer"]
    assert "assistant.use" not in by_code["data_entry_operator"]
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
