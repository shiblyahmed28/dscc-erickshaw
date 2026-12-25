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
        "officer": 30,
        "police_inspector": 30,
        "case_officer": 30,
        "finance_officer": 30,
        "collection_desk": 15,
        "data_entry_operator": 10,
        "police_operator": 10,
        "manufacturer_user": 10,
        "police_viewer": 5,
        "report_viewer": 5,
        "auditor": 0,
        "licence_verification_officer": 30,  # X3.5: the licensing roles (REVISION_X §10)
        "dl_examiner": 30,
        "dl_issuing_officer": 30,
        "garage_inspector": 30,
        "licence_issuer": 30,
        "committee_chair": 0,  # X3.4: a committee seat is not seniority
        "committee_member": 0,
    }
    # X10.1: the Reviewer (`verification_officer`) was merged into `officer` (24 roles, was 25)
    assert len(ROLE_CODES) == 24 and "citizen" not in ROLE_CODES
    assert "verification_officer" not in ROLE_CODES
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


# ------------------------------------------------------------------ X3.5: modules


def test_every_permission_and_settings_group_names_a_module():
    from apps.core.modules import MODULE_CODES
    from apps.core.settings_registry import GROUP_MODULES, REGISTRY

    assert {p.module for p in PERMISSIONS} <= set(MODULE_CODES)
    assert {d.module for d in REGISTRY.values()} <= set(MODULE_CODES)
    assert set(GROUP_MODULES) == {(d.owner, d.group) for d in REGISTRY.values()}  # no dead entry
    assert all(d.as_dict()["module"] == d.module for d in REGISTRY.values())
    # a settings permission sits in the module of the group it changes
    by_code = {p.code: p.module for p in PERMISSIONS}
    for definition in REGISTRY.values():
        if definition.permission.startswith("settings.") and not definition.managed:
            assert by_code[definition.permission] == definition.module, definition.permission


def test_only_administrators_may_change_a_master_setting():
    """REVISION_X §3: the DSCC, Police and System settings are the administrators' alone."""
    from apps.core.settings_registry import SETTINGS_PERMISSIONS

    admins = {"super_admin", "dscc_admin", "police_admin"}
    for role in DEFAULT_ROLES:
        if role.code not in admins:
            assert not role.permissions & SETTINGS_PERMISSIONS, role.code


def test_the_licensing_roles_of_revision_x_are_dscc_roles_with_their_pages():
    by_code = {r.code: r for r in DEFAULT_ROLES}
    needs = {
        "licence_verification_officer": {"application.verify_documents", "approval.act"},
        "dl_examiner": {"appointment.schedule", "checklist.fill", "approval.act"},
        # decides on the exam, so it reads the signed score sheet, and only reads it
        "dl_issuing_officer": {"approval.act", "page.licences", "page.checklists"},
        "garage_inspector": {
            "page.garages",
            "appointment.schedule",
            "checklist.fill",
            "approval.act",
        },
        "licence_issuer": {"approval.act", "page.licences"},
    }
    for code, permissions in needs.items():
        role = by_code[code]
        assert role.kind == "DSCC" and not role.is_org_admin
        assert permissions <= role.permissions, code
        # no money, no user or settings administration
        assert not {p for p in role.permissions if p.startswith(("payment.", "user.", "settings."))}


def test_every_role_a_default_policy_names_can_act_on_its_stage():
    """ADR-X84: a stage whose role lacks ``approval.act`` can only be finished by an
    administrator. The garage site visit and the driving exam were like that until 2026-12-08."""
    from apps.workflow.management.commands import seed_policies as policies

    chains = [policies.NEW_REGISTRATION]
    chains += [policies._licence_chain(t, fee) for t, _bn, _en, fee in policies.LICENCE_CHAINS]
    named = {
        step["role"]
        for chain in chains
        for step in chain
        if step.get("role") and step["stage_kind"] == policies.StageKind.TASK
    }
    by_code = {r.code: r for r in DEFAULT_ROLES}
    assert {"garage_inspector", "dl_examiner"} <= named
    missing = sorted(
        code
        for code in named
        if not {"approval.act", "page.approvals"} <= by_code[code].permissions
    )
    assert missing == []


def test_the_driving_exam_page_is_not_the_garage_inspectors():
    """B-045: the two roles share ``appointment.schedule``, not each other's page."""
    by_code = {r.code: r.permissions for r in DEFAULT_ROLES}

    assert "page.driving_exam" in by_code["dl_examiner"]
    assert "page.driving_exam" not in by_code["garage_inspector"]
    assert "page.garages" not in by_code["dl_examiner"]
