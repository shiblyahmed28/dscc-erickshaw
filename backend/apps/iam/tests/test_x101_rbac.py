# ruff: noqa: F811
"""X10.1 (ADR-X82): the RBAC tests — every endpoint guarded, the role matrix of docs/RBAC.md, the
zones, the Reviewer merged into the Officer, the cache, and no admin widening their own role."""

import importlib

import pytest
from django.apps import apps as django_apps
from rest_framework.test import APIClient

from apps.core.exceptions import BusinessRuleError, ConflictError
from apps.core.models import AuditLog
from apps.fleet.tests.factories import make_zone
from apps.iam import docgen
from apps.iam.enums import ScopeType
from apps.iam.models import Permission, Role, RolePermission, UserRole
from apps.iam.registry import RETIRED_ROLES, ROLE_CODES
from apps.iam.role_matrix import MATRIX as ROLE_MATRIX
from apps.iam.selectors import effective_access
from apps.iam.services import roles as svc
from apps.iam.services import users as user_svc
from apps.iam.services._common import AssignmentInput

# the zone test's fixtures (an approved application in a world zone), as other cross-app tests take
# them from the workflow tests (``masters`` and ``object_store`` are autouse there and here)
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_issuance import approved, object_store  # noqa: F401

pytestmark = pytest.mark.django_db

# ------------------------------------------------------------------ 1. every endpoint is guarded

# The only operations that answer without a permission code. Each one is public by design or
# serves the signed-in user's own data; anything else must name a permission (docs/RBAC.md §10).
PUBLIC = {
    "/api/v1/public/ride/places/",  # RD1.1: the fare box of the homepage
    "/api/v1/public/ride/fare/",
    "/api/v1/ride/auth/otp/start/",  # RD1.2: the ride app before its sign-in
    "/api/v1/ride/auth/otp/verify/",
    "/api/v1/ride/auth/refresh/",
    "/api/v1/ride/auth/logout/",
    "/api/docs/",  # the OpenAPI viewer (the schema below; development)
    "/api/schema/",
    "/api/v1/health/",
    "/api/v1/health/live/",
    "/api/v1/core/csp-headers/",  # X18: the public policy, asked for by nginx
    "/api/v1/core/csp-report/",  # X18: a browser reports a violation
    "/api/v1/public/app/paid/",  # "go back to the app" after paying; says nothing (M3.3)
    "/api/v1/public/homepage/",  # the published homepage content (X10.8)
    "/api/v1/public/homepage/media/{media_id}/",  # a published picture or PDF (X10.8)
    "/api/v1/public/application-status/",  # number + mobile, neutral failure, throttled (X10.8)
    "/api/v1/public/appearance.css",  # the published looks, colours and fonts only (X12.2)
    "/api/v1/core/appearance/",  # the default UI style, for the sign-in pages (X12.1)
    "/api/v1/core/city/",  # the city's name and logo for the sign-in pages (X2.5)
    "/api/v1/core/city/logo/",
    "/api/v1/finance/callbacks/{channel}/",  # the payment gateways (signed callbacks)
    "/api/v1/finance/return/{channel}/",
    "/api/v1/finance/mock-gateway/checkout/{payment_no}/",  # refused outside dev (rule 18)
    "/api/v1/public/citizen/code/",  # sign-up and reset (rate limited, neutral answers)
    "/api/v1/public/citizen/password-reset/",
    "/api/v1/public/citizen/set-password/",
    "/api/v1/public/citizen/signup/",
    "/api/v1/public/qr-public-key/",
    "/api/v1/public/receipts/{token}/",  # a receipt's opaque token
    "/api/v1/public/verify/{token}/",
    "/api/v1/public/zones/",
    "/api/v1/assistant/citizen/message/",  # the citizen help chat: a visitor gets public answers
    # only, a signed-in citizen their own records, staff are refused (X10.5, X14)
    "/api/v1/tags/reads/",  # UHF readers: no login, one HMAC credential per reader (ADR-X114)
    "/api/v1/mobile/health/",  # "Test connection" of the app: says only that it is up (M0.3)
}
SIGNED_IN = {
    "/api/v1/iam/me/",  # one's own account, profile, contacts and notifications
    "/api/v1/iam/me/contact/code/",
    "/api/v1/iam/me/contact/confirm/",
    "/api/v1/iam/me/preferences/",
    "/api/v1/mobile/me/",  # the signed-in account and its own permission flags (M0.3)
    "/api/v1/iam/me/profile/",
    "/api/v1/iam/me/profile/photo/",
    "/api/v1/notify/me/",
    "/api/v1/notify/me/devices/",
    "/api/v1/notify/me/devices/remove/",
    "/api/v1/notify/me/read-all/",
    "/api/v1/notify/me/unread-count/",
    "/api/v1/notify/me/{pk}/read/",
    "/api/v1/core/files/{pk}/url/",  # the file's own access rules (core.files.can_access)
    "/api/v1/core/settings/",  # each setting checks its own permission (docgen EXTRA_CHECKS)
    "/api/v1/core/settings/{key}/history/",
    "/api/v1/core/settings/{key}/versions/",
    "/api/v1/geo/lookup/areas/",  # address lookups every address form needs (R1.3)
    "/api/v1/geo/lookup/wards/",
    "/api/v1/iam/act-as/citizens/",  # the view refuses anyone but the super admin
    "/api/v1/iam/act-as/manufacturers/",
    "/api/v1/qr/{token}/resolve/",  # staff only, checked in the view (R2.2)
    "/api/v1/reports/modules/{module}/",  # staff; each figure checks its own permission (X3.5)
}


def test_every_api_operation_names_a_permission_or_is_on_the_allowlist():
    unguarded = []
    for path, method, access in docgen.endpoints():
        main = access.split(";")[0].strip()
        if main.startswith("`"):
            continue  # a permission code (HasPermission)
        if main == "IsCitizenUser" and "/citizen/" in path:
            continue  # the citizen portal: own records only (rule 19)
        if main == "HasRideAccount" and path.startswith("/api/v1/ride/"):
            continue  # the ride app: its own token, its own records only (ADR-RD-01)
        if main == "public" and path in PUBLIC:
            continue
        if main in ("IsAuthenticated", "IsStaffUser") and path in SIGNED_IN:
            continue
        unguarded.append(f"{method} {path} ({main})")
    assert unguarded == []


def test_the_allowlist_names_only_operations_that_exist():
    paths = {p for p, _, _ in docgen.endpoints()}
    assert (PUBLIC | SIGNED_IN) - paths == set()


def test_the_police_api_root_is_gone():
    # X10.1: the router's browsable root answered any signed-in user
    assert "/api/v1/police/" not in {p for p, _, _ in docgen.endpoints()}


def test_every_staff_view_without_a_permission_code_is_denied(make_actor):
    """``HasPermission`` with no code declared fails closed (docs/RBAC.md §6)."""
    from apps.core.permissions import HasPermission

    class View:
        permission_map: dict[str, str] = {}
        action = "list"

    class Request:
        method = "GET"
        user = make_actor("dscc_admin")

    assert HasPermission().has_permission(Request(), View()) is False


# ------------------------------------------------------------------ 2. the role matrix

MATRIX = [row._asdict() for row in ROLE_MATRIX]  # the table of docs/RBAC.md §10


def test_the_matrix_covers_the_human_s_roles_and_names_real_codes():
    roles = {r["role"] for r in MATRIX}
    assert (
        {
            "super_admin",
            "dscc_admin",
            "data_entry_operator",
            "officer",
            "police_inspector",
            "police_countersigner",
            "cro",
            "finance_officer",
            "case_officer",
            "auditor",
        }
        <= roles
        <= ROLE_CODES
    )
    from apps.iam.registry import PERMISSION_CODES

    for row in MATRIX:
        for key in ("pages_allowed", "pages_refused", "actions_allowed", "actions_refused"):
            assert set(row[key]) <= PERMISSION_CODES, (row["role"], key)
        pages = row["pages_allowed"] + row["pages_refused"]
        assert all(c.startswith("page.") for c in pages)


def _one_get_operation(code: str) -> str | None:
    """A GET without path parameters that needs exactly ``code`` (the page's list or summary)."""
    for path, method, access in docgen.endpoints():
        if method == "GET" and "{" not in path and access == f"`{code}`":
            return path
    return None


@pytest.mark.parametrize("row", MATRIX, ids=[r["role"] for r in MATRIX])
def test_each_default_role_holds_exactly_what_the_matrix_says(row, make_actor):
    user = make_actor(row["role"])
    access = effective_access(user)
    for code in (*row["pages_allowed"], *row["actions_allowed"]):
        assert access.has(code), f"{row['role']} should hold {code}"
    for code in (*row["pages_refused"], *row["actions_refused"]):
        assert not access.has(code), f"{row['role']} must not hold {code}"


@pytest.mark.parametrize("row", MATRIX, ids=[r["role"] for r in MATRIX])
def test_the_api_obeys_the_matrix_page_by_page(row, make_actor):
    client = APIClient()
    client.force_authenticate(make_actor(row["role"]))
    checked = 0
    for code in row["pages_allowed"]:
        path = _one_get_operation(code)
        if path is not None:
            assert client.get(path).status_code != 403, (row["role"], code, path)
            checked += 1
    for code in row["pages_refused"]:
        path = _one_get_operation(code)
        if path is not None:
            assert client.get(path).status_code == 403, (row["role"], code, path)
            checked += 1
    assert checked >= 1, f"{row['role']}: no page of the row was checked on the API"


def test_the_page_by_page_check_reaches_the_api_for_most_pages():
    """72 of the matrix's 82 pages have a list or summary operation of their own; if an endpoint is
    renamed or its permission changes, this number drops and the matrix must be looked at again."""
    pages = [c for r in MATRIX for c in (*r["pages_allowed"], *r["pages_refused"])]
    assert len(pages) == 82
    assert sum(1 for c in pages if _one_get_operation(c)) == 72


def test_the_auditor_holds_no_action_that_changes_anything():
    from apps.iam.registry import DEFAULT_ROLES, PERMISSIONS

    kinds = {p.code: p.kind for p in PERMISSIONS}
    auditor = next(r for r in DEFAULT_ROLES if r.code == "auditor")
    actions = {c for c in auditor.permissions if kinds[c] == "ACTION"}
    # reading the audit log, the live map, documents and Mushak; the assistant; the QR scan
    assert actions <= {
        "audit.view",
        "gps.view_live",
        "document.view",
        "chassis.view",
        "finance.mushak_view",
        "assistant.use",
    }


# ------------------------------------------------------------------ 3. zones


@pytest.fixture
def zone_world(world, person, django_capture_on_commit_callbacks):
    from django.core.management import call_command
    from django.utils import timezone

    call_command("seed_rules", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)
    app, _ = approved(world, person, django_capture_on_commit_callbacks)
    return app


def test_an_officer_of_zone_a_cannot_reach_zone_b_and_an_all_zones_officer_can(
    zone_world, world, person
):
    app = zone_world
    other = make_zone("Z8", "খ", "KHA")
    inside = APIClient()
    inside.force_authenticate(person("officer"))
    outside = APIClient()
    outside.force_authenticate(person("officer", zone=other))
    everywhere = APIClient()
    everywhere.force_authenticate(person("officer", scope=ScopeType.ALL))
    base = "/api/v1/workflow/applications/"

    def ids(client):
        body = client.get(base).json()
        return {r["id"] for r in (body["results"] if isinstance(body, dict) else body)}

    assert str(app.pk) in ids(inside) and str(app.pk) in ids(everywhere)
    assert str(app.pk) not in ids(outside)
    assert inside.get(f"{base}{app.pk}/").status_code == 200
    assert everywhere.get(f"{base}{app.pk}/").status_code == 200
    assert outside.get(f"{base}{app.pk}/").status_code == 404
    # acting on it is refused as well (not found: the record is outside the officer's reach)
    out = outside.post(f"{base}{app.pk}/recheck/", {}, format="json")
    assert out.status_code in (403, 404)


def test_a_zone_scope_in_the_assignment_is_what_the_access_carries(make_actor, rbac):
    z1, z2 = make_zone("Z1", "ক", "KA"), make_zone("Z2", "খ", "KHA")
    user = make_actor("data_entry_operator")
    UserRole.objects.filter(user=user).update(scope_type=ScopeType.OP_ZONE, scope_ids=[z1.pk])
    from apps.iam import access as cache

    cache.bump_user_version(user.pk)
    scopes = effective_access(user).scopes_for("page.applications")
    assert [s.type for s in scopes] == [ScopeType.OP_ZONE]
    assert scopes[0].ids == frozenset({str(z1.pk)}) and str(z2.pk) not in scopes[0].ids


# ------------------------------------------------------------------ 4. the merge migration


def _merge_module():
    return importlib.import_module("apps.iam.migrations.0023_x101_merge_reviewer_into_officer")


def test_the_merge_migration_moves_the_reviewers_and_the_reverse_restores_them(
    make_actor, django_user_model
):
    mig = _merge_module()
    officer = Role.objects.get(code="officer")
    reviewer = Role.objects.create(
        code="verification_officer",
        name_bn="যাচাই কর্মকর্তা",
        name_en="Verification officer",
        rank=35,
        is_system=True,
    )
    extra = Permission.objects.get(code="settings.geo_manage")  # a right the officer lacks
    assert not RolePermission.objects.filter(role=officer, permission=extra).exists()
    RolePermission.objects.create(role=reviewer, permission=extra)
    zone = make_zone("Z5", "ঙ", "NGA")
    user = make_actor("data_entry_operator")
    old = UserRole.objects.create(
        user=user, role=reviewer, scope_type=ScopeType.OP_ZONE, scope_ids=[zone.pk]
    )
    rank_before = officer.rank

    mig.merge(django_apps, None)

    reviewer.refresh_from_db()
    officer.refresh_from_db()
    assert reviewer.is_active is False and UserRole.objects.filter(pk=old.pk).exists()
    copy = UserRole.objects.get(user=user, role=officer)
    assert copy.scope_type == ScopeType.OP_ZONE and copy.scope_ids == [zone.pk]
    assert RolePermission.objects.filter(role=officer, permission=extra).exists()
    assert officer.rank == max(rank_before, 35)
    assert effective_access(user).has("settings.geo_manage")
    ledger = AuditLog.objects.filter(entity="iam.role", entity_id=str(reviewer.pk)).latest("id")
    assert (ledger.after or {})["merged_into"] == "officer"

    mig.merge(django_apps, None)  # running it again adds nothing
    assert UserRole.objects.filter(user=user, role=officer).count() == 1

    mig.unmerge(django_apps, None)

    reviewer.refresh_from_db()
    officer.refresh_from_db()
    assert reviewer.is_active is True and officer.rank == rank_before
    assert not UserRole.objects.filter(user=user, role=officer).exists()
    assert UserRole.objects.filter(pk=old.pk, role=reviewer).exists()
    assert not RolePermission.objects.filter(role=officer, permission=extra).exists()


def test_the_reviewer_is_not_a_default_role_and_cannot_come_back(make_actor):
    assert {"verification_officer"} == RETIRED_ROLES and not RETIRED_ROLES & ROLE_CODES
    retired = Role.objects.create(
        code="verification_officer", name_bn="যা", name_en="Rev", is_active=False, is_system=True
    )
    with pytest.raises(ConflictError) as e:
        svc.update_role(actor=make_actor("super_admin"), role=retired, changes={"is_active": True})
    assert e.value.code == "ROLE_RETIRED"
    with pytest.raises(BusinessRuleError) as e2:
        user_svc.add_assignment(
            actor=make_actor("super_admin"),
            user=make_actor("officer"),
            item=AssignmentInput(role_id=retired.pk),
        )
    assert e2.value.code == "ROLE_NOT_FOUND"


def test_the_workflow_migration_points_steps_at_the_officer_and_back(make_actor):
    mig = importlib.import_module("apps.workflow.migrations.0020_x101_reviewer_steps_to_officer")
    from apps.workflow.models import ApprovalPolicy, ApprovalStep

    reviewer = Role.objects.create(code="verification_officer", name_bn="যা", name_en="Rev")
    officer = Role.objects.get(code="officer")
    policy = ApprovalPolicy.objects.create(
        application_type="NEW", version=99, is_active=False, name_bn="ক", name_en="x"
    )
    step = ApprovalStep.objects.create(
        policy=policy, step_no=1, name_bn="যাচাই", name_en="Verify", role=reviewer, mode="ANY_ONE"
    )
    mig.forward(django_apps, None)
    step.refresh_from_db()
    assert step.role == officer
    mig.backward(django_apps, None)
    step.refresh_from_db()
    assert step.role == reviewer


# ------------------------------------------------------------------ 5. cache and escalation


def test_a_role_change_reaches_the_user_at_the_next_request(make_actor):
    admin = make_actor("super_admin")
    role = svc.create_role(
        actor=admin, code="desk_x101", name_bn="ডেস্ক", name_en="Desk", permission_codes=[]
    )
    user = make_actor("report_viewer")
    UserRole.objects.create(user=user, role=role)
    from apps.iam import access as cache

    cache.bump_user_version(user.pk)
    client = APIClient()
    client.force_authenticate(user)
    assert "page.licences" not in client.get("/api/v1/iam/me/").json()["permissions"]
    effective_access(user)  # cached now
    svc.set_role_permissions(actor=admin, role=role, codes=["page.licences"])
    assert "page.licences" in client.get("/api/v1/iam/me/").json()["permissions"]
    svc.update_role(actor=admin, role=role, changes={"is_active": False})
    assert "page.licences" not in client.get("/api/v1/iam/me/").json()["permissions"]


@pytest.mark.parametrize("target", ["dscc_admin", "super_admin"])
def test_an_admin_cannot_edit_the_admin_roles(make_actor, target):
    admin = make_actor("dscc_admin")
    role = Role.objects.get(code=target)
    with pytest.raises(BusinessRuleError) as e:
        svc.update_role(actor=admin, role=role, changes={"name_en": "Mine"})
    assert e.value.code == "ORG_FORBIDDEN"
    with pytest.raises(BusinessRuleError):
        svc.set_role_permissions(actor=admin, role=role, codes=["page.dashboard"])
    client = APIClient()
    client.force_authenticate(admin)
    # 403, or 404 where the role is not even listed for them (the SYSTEM role)
    out = client.patch(f"/api/v1/iam/roles/{role.pk}/", {"name_en": "x"}, format="json")
    assert out.status_code in (403, 404)
    # the super admin may
    svc.update_role(actor=make_actor("super_admin"), role=role, changes={"name_en": "Renamed"})


def test_an_admin_cannot_give_themselves_more_than_they_hold(make_actor):
    police_admin = make_actor("police_admin")
    own = Role.objects.get(code="police_admin")
    # a custom role with a right the police administrator lacks is refused (the ceiling)
    with pytest.raises(BusinessRuleError) as e:
        svc.create_role(
            actor=police_admin,
            code="police_more",
            name_bn="বেশি",
            name_en="More",
            permission_codes=["invoice.cancel"],
        )
    assert e.value.code == "PERMISSION_CEILING"
    # nor can they add it to their own role
    codes = sorted(set(svc.role_permission_codes(own)) | {"invoice.cancel"})
    with pytest.raises(BusinessRuleError):
        svc.set_role_permissions(actor=police_admin, role=own, codes=codes)
    # nor take the super admin role
    with pytest.raises(ConflictError):
        user_svc.add_assignment(
            actor=make_actor("dscc_admin"),
            user=make_actor("dscc_admin"),
            item=AssignmentInput(role_id=Role.objects.get(code="super_admin").pk),
        )


# ------------------------------------------------------------------ 6. default zones


def test_a_custom_role_carries_default_zones_and_they_are_checked(make_actor):
    admin = make_actor("dscc_admin")
    z1 = make_zone("Z1", "ক", "KA")
    role = svc.create_role(
        actor=admin,
        code="driving_desk_z1",
        name_bn="ড্রাইভিং ডেস্ক জোন-১",
        name_en="Driving desk Zone-1",
        permission_codes=["page.licences", "page.applications"],
        default_scope_type=ScopeType.OP_ZONE,
        default_scope_ids=[z1.pk],
    )
    assert role.default_scope_type == ScopeType.OP_ZONE and role.default_scope_ids == [str(z1.pk)]
    row = AuditLog.objects.filter(entity="iam.role", entity_id=str(role.pk)).latest("id")
    assert (row.after or {})["default_scope_type"] == "OP_ZONE"
    with pytest.raises(BusinessRuleError) as e:
        svc.update_role(actor=admin, role=role, changes={"default_scope_type": ScopeType.WARD})
    assert e.value.code == "SCOPE_INVALID"  # a ward scope needs ward ids, not zone ids
    role = svc.update_role(actor=admin, role=role, changes={"default_scope_type": ScopeType.ALL})
    assert role.default_scope_type == ScopeType.ALL and role.default_scope_ids == []
    with pytest.raises(BusinessRuleError):
        svc.create_role(
            actor=admin,
            code="bad_default",
            name_bn="খ",
            name_en="Bad",
            default_scope_type=ScopeType.ALL,
            default_scope_ids=[z1.pk],
        )


def test_the_roles_api_returns_and_takes_the_default_zones(make_actor):
    admin = make_actor("dscc_admin")
    z1 = make_zone("Z1", "ক", "KA")
    client = APIClient()
    client.force_authenticate(admin)
    out = client.post(
        "/api/v1/iam/roles/",
        {
            "code": "driving_desk_api",
            "name_bn": "ড্রাইভিং ডেস্ক",
            "name_en": "Driving desk",
            "permissions": ["page.licences"],
            "default_scope_type": "OP_ZONE",
            "default_scope_ids": [str(z1.pk)],
        },
        format="json",
    )
    assert out.status_code == 201, out.json()
    assert out.json()["default_scope_type"] == "OP_ZONE"
    assert out.json()["default_scope_ids"] == [str(z1.pk)]
    listed = {r["code"]: r for r in client.get("/api/v1/iam/roles/").json()}
    assert listed["driving_desk_api"]["default_scope_ids"] == [str(z1.pk)]
    assert "verification_officer" not in listed


def test_a_copy_with_its_own_list_keeps_what_was_unticked(make_actor):
    """Bug found by the X10.1 e2e: the copy's rights were added back to the edited list, so a
    right unticked after "start from an existing role" came back on save."""
    admin = make_actor("dscc_admin")
    source = Role.objects.get(code="dl_examiner")
    wanted = sorted(set(svc.role_permission_codes(source)) - {"page.dashboard"})
    role = svc.create_role(
        actor=admin,
        code="copy_edited",
        name_bn="অনুলিপি",
        name_en="Copy",
        copy_from_id=source.pk,
        permission_codes=wanted,
    )
    assert svc.role_permission_codes(role) == wanted and "page.dashboard" not in wanted
    plain = svc.create_role(
        actor=admin, code="copy_plain", name_bn="অনুলিপি", name_en="Copy", copy_from_id=source.pk
    )
    assert svc.role_permission_codes(plain) == svc.role_permission_codes(source)


# ------------------------------------------------------------------ 7. more zone-scoped lists


@pytest.fixture
def issued_world(world, person, django_capture_on_commit_callbacks):
    from django.core.management import call_command
    from django.utils import timezone

    from apps.workflow import issuance

    call_command("seed_rules", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)
    app, _ = approved(world, person, django_capture_on_commit_callbacks)
    return issuance.issue_registration(application_id=app.pk)


@pytest.mark.parametrize(
    ("path", "key"),
    [
        ("/api/v1/fleet/vehicles/", "vehicle"),
        ("/api/v1/fleet/registrations/", "registration"),
    ],
)
def test_zone_scope_holds_on_the_vehicle_and_registration_lists(issued_world, person, path, key):
    reg = issued_world
    wanted = str(reg.vehicle_id) if key == "vehicle" else str(reg.pk)

    def ids(user):
        client = APIClient()
        client.force_authenticate(user)
        response = client.get(path, {"page_size": 100})
        assert response.status_code == 200, (path, response.status_code)
        body = response.json()
        return {str(r["id"]) for r in (body["results"] if isinstance(body, dict) else body)}

    assert wanted in ids(person("officer"))
    assert wanted in ids(person("officer", scope=ScopeType.ALL))
    assert wanted not in ids(person("officer", zone=make_zone("Z8", "খ", "KHA")))


# ------------------------------------------------------------------ 8. the other merge migrations


def _notify_mig():
    return importlib.import_module("apps.notify.migrations.0007_x101_reviewer_audience_to_officer")


def test_the_notify_migration_renames_merges_and_undoes(db):
    from apps.notify.models import EventRule

    old, new = "ZONE_ROLE:verification_officer", "ZONE_ROLE:officer"
    EventRule.objects.filter(audience__in=[old, new]).delete()
    alone = EventRule.objects.create(event_code="x101.alone", audience=old, channels=["IN_APP"])
    target = EventRule.objects.create(event_code="x101.both", audience=new, channels=["IN_APP"])
    merged = EventRule.objects.create(event_code="x101.both", audience=old, channels=["EMAIL"])
    off_target = EventRule.objects.create(event_code="x101.off", audience=new, channels=["IN_APP"])
    off = EventRule.objects.create(
        event_code="x101.off", audience=old, channels=["EMAIL"], is_active=False
    )

    _notify_mig().forward(django_apps, None)

    for r in (alone, target, merged, off_target, off):
        r.refresh_from_db()
    assert alone.audience == new
    assert target.channels == ["EMAIL", "IN_APP"] and merged.is_active is False
    assert off_target.channels == ["IN_APP"]  # a switched-off rule adds no channel

    _notify_mig().backward(django_apps, None)

    for r in (alone, target, merged, off_target, off):
        r.refresh_from_db()
    assert alone.audience == old and target.channels == ["IN_APP"] and merged.is_active is True
    assert off.is_active is False and off_target.channels == ["IN_APP"]


def test_the_workflow_migration_moves_open_tasks_and_application_steps_only(zone_world):
    mig = importlib.import_module("apps.workflow.migrations.0020_x101_reviewer_steps_to_officer")
    from apps.workflow.models import ApplicationStep, ApprovalTask

    app = zone_world
    reviewer = Role.objects.create(code="verification_officer", name_bn="যা", name_en="Rev")
    officer = Role.objects.get(code="officer")
    step = ApplicationStep.objects.filter(application=app).first()
    assert step is not None
    step.role = reviewer
    step.save(update_fields=["role"])
    open_task = ApprovalTask.objects.create(
        application=app, step=step, assignee_role=reviewer, status="PENDING"
    )
    done_task = ApprovalTask.objects.create(
        application=app, step=step, assignee_role=reviewer, status="APPROVED"
    )

    mig.forward(django_apps, None)
    for o in (step, open_task, done_task):
        o.refresh_from_db()
    assert step.role == officer and open_task.assignee_role == officer
    assert done_task.assignee_role == reviewer  # history keeps its role

    mig.backward(django_apps, None)
    for o in (step, open_task):
        o.refresh_from_db()
    assert step.role == reviewer and open_task.assignee_role == reviewer


def test_nothing_to_move_writes_no_ledger(db):
    mig = importlib.import_module("apps.workflow.migrations.0020_x101_reviewer_steps_to_officer")
    Role.objects.create(code="verification_officer", name_bn="যা", name_en="Rev")
    before = AuditLog.objects.filter(entity="workflow.role_merge").count()
    mig.forward(django_apps, None)
    assert AuditLog.objects.filter(entity="workflow.role_merge").count() == before


def test_an_assignment_of_an_inactive_role_reads_ended_and_the_retired_role_is_not_listed(
    make_actor,
):
    from apps.iam.selectors import assignment_status

    retired = Role.objects.create(
        code="verification_officer", name_bn="যা", name_en="Rev", is_active=False
    )
    user = make_actor("officer")
    old = UserRole.objects.create(user=user, role=retired)
    assert assignment_status(old) == "ENDED"
    client = APIClient()
    client.force_authenticate(make_actor("super_admin"))
    codes = {r["code"] for r in client.get("/api/v1/iam/roles/").json()}
    assert "verification_officer" not in codes and "officer" in codes
    with pytest.raises(ConflictError) as e:
        svc.set_role_permissions(actor=make_actor("super_admin"), role=retired, codes=[])
    assert e.value.code == "ROLE_RETIRED"


def test_a_role_an_approval_chain_waits_for_cannot_be_switched_off(make_actor):
    from apps.workflow.models import ApprovalPolicy, ApprovalStep

    boss = make_actor("super_admin")
    role = svc.create_role(
        actor=boss, code="chain_role", name_bn="ধাপ", name_en="Chain", rank=10, permission_codes=[]
    )
    policy = ApprovalPolicy.objects.create(
        application_type="NEW", version=990, is_active=False, name_bn="প", name_en="P"
    )
    ApprovalStep.objects.create(policy=policy, step_no=1, name_bn="প", name_en="P", role=role)
    svc.update_role(actor=boss, role=role, changes={"is_active": False})
    svc.update_role(actor=boss, role=role, changes={"is_active": True})
    ApprovalPolicy.objects.filter(application_type="NEW", op_zone=None).update(is_active=False)
    ApprovalPolicy.objects.filter(pk=policy.pk).update(is_active=True)
    with pytest.raises(ConflictError) as e:
        svc.update_role(actor=boss, role=role, changes={"is_active": False})
    assert e.value.code == "ROLE_HAS_WORK"


@pytest.mark.parametrize("has_officer_rule", [True, False])
def test_a_rule_for_the_retired_reviewer_role_goes_to_the_officer(has_officer_rule):
    from apps.notify.models import EventRule

    EventRule.objects.filter(event_code="task.assigned").delete()
    old = EventRule.objects.create(
        event_code="task.assigned", audience="ROLE:verification_officer", channels=["EMAIL"]
    )
    if has_officer_rule:
        EventRule.objects.create(
            event_code="task.assigned", audience="ROLE:officer", channels=["IN_APP"]
        )
    name = "apps.notify.migrations.0010_x11_role_audience_reviewer"
    importlib.import_module(name).forward(django_apps, None)
    live = EventRule.objects.get(event_code="task.assigned", is_active=True)
    assert live.audience == "ROLE:officer"
    assert live.channels == (["EMAIL", "IN_APP"] if has_officer_rule else ["EMAIL"])
    old.refresh_from_db()
    assert old.is_active is not has_officer_rule
