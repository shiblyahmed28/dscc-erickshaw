# ruff: noqa: F811
"""W11.1: reports builder - saved definitions, builder API, async exports (Excel/CSV/PDF)."""

from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.compliance.models import FitnessCertificate
from apps.core import events
from apps.core.models import EventLog
from apps.enforcement.enums import CaseStatus
from apps.enforcement.models import EnfCase, EnfOffenceType
from apps.iam import access
from apps.iam.enums import OrganisationKind, ScopeType
from apps.iam.models import Permission, Role, RolePermission, UserRole, organisation_of_kind
from apps.iam.testing import user_kwargs_for_role
from apps.notify import audiences, catalogue
from apps.police.models import PoliceDivision
from apps.reports import cache
from apps.reports import filters as report_filters
from apps.reports.models import ReportDefinition, ReportExport
from apps.workflow.models import Application
from apps.workflow.tests.test_engine import masters  # noqa: F401  (fixture for seed data)

pytestmark = pytest.mark.django_db
_n = __import__("itertools").count(1)
R = "/api/v1/reports/"


def api(user=None) -> APIClient:
    c = APIClient()
    if user is not None:
        c.force_authenticate(user)
    return c


def f(**params):
    return report_filters.parse({"period": "today", **params})


@pytest.fixture(autouse=True)
def seeds(db, masters):
    call_command("seed_rules", verbosity=0)
    call_command("seed_fees", verbosity=0)
    call_command("seed_police", verbosity=0)
    call_command("seed_settings", verbosity=0)
    cache.invalidate()


@pytest.fixture
def rbac_role_with(django_user_model):
    """A staff user whose only role is a custom one holding one permission."""

    def make(code: str):
        call_command("seed_permissions", verbosity=0)
        n = next(_n)
        user = django_user_model.objects.create_user(
            f"one{n}@dscc.local",
            "pw-12345-test",
            user_type="STAFF",
            organisation=organisation_of_kind(OrganisationKind.DSCC),
        )
        role = Role.objects.create(
            code=f"one_page_{n}", name_bn="এক", name_en="One", organisation_kind="DSCC"
        )
        RolePermission.objects.create(role=role, permission=Permission.objects.get(code=code))
        UserRole.objects.create(user=user, role=role)
        return user

    return make


@pytest.fixture
def division(db):
    return PoliceDivision.objects.get(code="WARI")


@pytest.fixture
def offence_type(db):
    return EnfOffenceType.objects.create(
        offence_code="R19-TEST-001",
        title_bn="পরীক্ষা অপরাধ",
        title_en="Test offence",
        is_active=True,
    )


@pytest.fixture
def actor(django_user_model):
    n = next(_n)
    user = django_user_model.objects.create_user(
        f"adm{n}@dscc.local",
        "pw-12345-test",
        user_type="STAFF",
        full_name_en=f"Admin {n}",
        **user_kwargs_for_role("super_admin"),
    )
    UserRole.objects.create(
        user=user,
        role=Role.objects.get(code="super_admin"),
        scope_type=ScopeType.ALL,
        scope_ids=[],
    )
    access.bump_user_version(user.pk)
    return user


@pytest.fixture
def police_officer(django_user_model, division):
    n = next(_n)
    user = django_user_model.objects.create_user(
        f"po{n}@police.local",
        "pw-12345-test",
        user_type="STAFF",
        full_name_en=f"Police Officer {n}",
        **user_kwargs_for_role("case_officer"),
    )
    UserRole.objects.create(
        user=user,
        role=Role.objects.get(code="case_officer"),
        scope_type=ScopeType.POLICE_DIVISION,
        scope_ids=[division.pk],
    )
    access.bump_user_version(user.pk)
    return user


@pytest.fixture
def police_inspector(django_user_model, division):
    n = next(_n)
    user = django_user_model.objects.create_user(
        f"pi{n}@police.local",
        "pw-12345-test",
        user_type="STAFF",
        full_name_en=f"Police Inspector {n}",
        **user_kwargs_for_role("police_inspector"),
    )
    UserRole.objects.create(
        user=user,
        role=Role.objects.get(code="police_inspector"),
        scope_type=ScopeType.POLICE_DIVISION,
        scope_ids=[division.pk],
    )
    access.bump_user_version(user.pk)
    return user


@pytest.fixture
def report_viewer(django_user_model):
    n = next(_n)
    user = django_user_model.objects.create_user(
        f"rv{n}@dscc.local",
        "pw-12345-test",
        user_type="STAFF",
        full_name_en=f"Report viewer {n}",
        **user_kwargs_for_role("report_viewer"),
    )
    UserRole.objects.create(
        user=user,
        role=Role.objects.get(code="report_viewer"),
        scope_type=ScopeType.ALL,
        scope_ids=[],
    )
    access.bump_user_version(user.pk)
    return user


@pytest.fixture
def same_org_admin(django_user_model):
    n = next(_n)
    user = django_user_model.objects.create_user(
        f"admin{n}@dscc.local",
        "pw-12345-test",
        user_type="STAFF",
        full_name_en=f"Second admin {n}",
        **user_kwargs_for_role("super_admin"),
    )
    UserRole.objects.create(
        user=user,
        role=Role.objects.get(code="super_admin"),
        scope_type=ScopeType.ALL,
        scope_ids=[],
    )
    access.bump_user_version(user.pk)
    return user


@pytest.fixture
def object_store(monkeypatch):
    """An in-memory object store (no MinIO needed)."""
    objects: dict[str, bytes] = {}
    from apps.core import storage

    monkeypatch.setattr(
        storage, "put_object", lambda key, data, content_type: objects.__setitem__(key, data)
    )
    monkeypatch.setattr(storage, "read_object", lambda key, *, max_bytes: objects[key][:max_bytes])
    monkeypatch.setattr(storage, "delete_object", lambda key: objects.pop(key, None))
    monkeypatch.setattr(
        storage,
        "presign_get",
        lambda key, name, **kw: (f"https://files.test/{key}", date(2030, 1, 1)),
    )
    return objects


# ------------------------------------------------------------------ saved definitions


def test_create_and_list_saved_definition(actor, police_officer):
    client = api(actor)
    payload = {
        "name_bn": "আবেদনের তালিকা",
        "name_en": "Application list",
        "dataset": "APPLICATIONS",
        "columns": ["application_no", "type", "state", "zone"],
        "filters": {},
        "period": {"period": "today"},
    }
    resp = client.post(R + "saved/", payload, format="json")
    assert resp.status_code == 201, resp.content
    data = resp.json()
    assert data["name_en"] == "Application list"
    assert data["dataset"] == "APPLICATIONS"
    assert data["created_by"] == str(actor.pk)
    assert data["organisation"] == str(actor.organisation.pk)

    # list - admin sees their own definition
    resp = api(actor).get(R + "saved/")
    assert resp.status_code == 200
    assert len(resp.json()) == 1

    # police officer (different org) sees nothing
    resp = api(police_officer).get(R + "saved/")
    assert resp.status_code == 200
    assert len(resp.json()) == 0


def test_run_definition_returns_rows(actor):
    Application.objects.create(
        application_no="APP-R-000001",
        type="NEW",
        state="APPROVED",
        op_zone=None,
        submitted_at=timezone.now(),
    )
    definition = ReportDefinition.objects.create(
        name_bn="টেস্ট",
        name_en="Test",
        dataset="APPLICATIONS",
        columns=["application_no", "type", "state"],
        filters={},
        period={},
        created_by=actor,
        organisation=actor.organisation,
    )
    resp = api(actor).post(f"{R}saved/{definition.pk}/run/", {}, format="json")
    assert resp.status_code == 200, resp.content
    data = resp.json()
    assert data["dataset"] == "APPLICATIONS"
    assert len(data["rows"]) == 1
    assert data["rows"][0]["application_no"] == "APP-R-000001"
    assert data["rows"][0]["type"] == "NEW"
    assert data["rows"][0]["state"] == "APPROVED"


def test_run_definition_column_whitelist(actor):
    Application.objects.create(
        application_no="APP-R-000002",
        type="NEW",
        state="DRAFT",
        op_zone=None,
        submitted_at=timezone.now(),
    )
    definition = ReportDefinition.objects.create(
        name_bn="টেস্ট ২",
        name_en="Test 2",
        dataset="APPLICATIONS",
        columns=["application_no"],  # only one column
        filters={},
        period={},
        created_by=actor,
        organisation=actor.organisation,
    )
    resp = api(actor).post(f"{R}saved/{definition.pk}/run/", {}, format="json")
    assert resp.status_code == 200
    data = resp.json()
    assert set(data["rows"][0].keys()) == {"application_no"}


def test_update_and_delete_owned_definition(actor):
    definition = ReportDefinition.objects.create(
        name_bn="পুরনো",
        name_en="Old",
        dataset="APPLICATIONS",
        columns=[],
        filters={},
        period={},
        created_by=actor,
        organisation=actor.organisation,
    )
    resp = api(actor).patch(
        f"{R}saved/{definition.pk}/",
        {"name_en": "Updated"},
        format="json",
    )
    assert resp.status_code == 200
    assert resp.json()["name_en"] == "Updated"

    resp = api(actor).delete(f"{R}saved/{definition.pk}/")
    assert resp.status_code == 204
    assert not ReportDefinition.objects.filter(pk=definition.pk).exists()


def test_cannot_update_another_users_definition(actor, police_officer):
    definition = ReportDefinition.objects.create(
        name_bn="অধিকার",
        name_en="Owned",
        dataset="APPLICATIONS",
        columns=[],
        filters={},
        period={},
        created_by=actor,
        organisation=actor.organisation,
    )
    resp = api(police_officer).patch(
        f"{R}saved/{definition.pk}/", {"name_en": "Hacked"}, format="json"
    )
    assert resp.status_code == 404  # cannot see another user's unshared definition


def test_shared_definition_is_visible_only_inside_its_organisation(
    actor, same_org_admin, police_officer
):
    definition = ReportDefinition.objects.create(
        name_bn="শেয়ার করা",
        name_en="Shared",
        dataset="APPLICATIONS",
        columns=["application_no"],
        filters={},
        period={},
        created_by=actor,
        organisation=actor.organisation,
        is_shared=True,
    )

    same_org = api(same_org_admin).get(R + "saved/")
    other_org = api(police_officer).get(R + "saved/")

    assert same_org.status_code == 200
    assert [row["id"] for row in same_org.json()] == [str(definition.pk)]
    assert other_org.status_code == 200
    assert other_org.json() == []


def test_report_viewer_cannot_export_without_export_permission(report_viewer):
    definition = ReportDefinition.objects.create(
        name_bn="প্রতিবেদন",
        name_en="Report",
        dataset="APPLICATIONS",
        columns=["application_no"],
        filters={},
        period={},
        created_by=report_viewer,
        organisation=report_viewer.organisation,
    )

    response = api(report_viewer).post(
        R + "exports/",
        {"definition_id": str(definition.pk), "format": "CSV"},
        format="json",
    )

    assert response.status_code == 403


def test_police_user_cannot_create_financial_dataset(police_officer):
    response = api(police_officer).post(
        R + "saved/",
        {
            "name_bn": "আর্থিক",
            "name_en": "Financial",
            "dataset": "PAYMENTS",
            "columns": ["invoice_no"],
        },
        format="json",
    )

    assert response.status_code == 403


def test_unpaid_invoice_appears_in_dues_with_exact_totals(actor, fleet):
    definition = ReportDefinition.objects.create(
        name_bn="বকেয়া",
        name_en="Dues",
        dataset="INVOICES_DUES",
        columns=["invoice_no", "total", "paid_total", "due", "overdue"],
        filters={},
        period={"period": "30d"},
        created_by=actor,
        organisation=actor.organisation,
    )

    response = api(actor).post(f"{R}saved/{definition.pk}/run/", {}, format="json")

    assert response.status_code == 200, response.content
    rows = response.json()["rows"]
    row = next(item for item in rows if item["invoice_no"] == fleet.owed.invoice_no)
    assert row["due"] == str(fleet.owed.balance)
    # the fleet owes two renewals (r4's and r2's), so the sum of the dues is both of them
    total = Decimal(fleet.owed.balance) + Decimal(fleet.open_invoice.balance)
    assert response.json()["totals"]["sums"]["due"] == f"{total:.2f}"


def test_fitness_report_scopes_police_division(police_inspector, division, fleet):
    other_division = PoliceDivision.objects.create(
        code="W11-OTHER",
        name_bn="অন্য বিভাগ",
        name_en="Other division",
    )
    in_scope = Application.objects.create(
        application_no="APP-R-FIT-IN",
        type="NEW",
        state="APPROVED",
        vehicle=fleet.r1.vehicle,
        op_zone=fleet.a,
        police_division=division,
        submitted_at=timezone.now(),
    )
    out_of_scope = Application.objects.create(
        application_no="APP-R-FIT-OUT",
        type="NEW",
        state="APPROVED",
        vehicle=fleet.r4.vehicle,
        op_zone=fleet.b,
        police_division=other_division,
        submitted_at=timezone.now(),
    )
    in_scope_certificate = FitnessCertificate.objects.get(vehicle=fleet.r1.vehicle)
    out_of_scope_certificate = FitnessCertificate.objects.get(vehicle=fleet.r4.vehicle)
    in_scope_certificate.inspection.application_id = in_scope.pk
    in_scope_certificate.inspection.save(update_fields=["application_id", "updated_at"])
    out_of_scope_certificate.inspection.application_id = out_of_scope.pk
    out_of_scope_certificate.inspection.save(update_fields=["application_id", "updated_at"])
    fleet.r1.application_id = in_scope.pk
    fleet.r1.save(update_fields=["application_id", "updated_at"])
    fleet.r4.application_id = out_of_scope.pk
    fleet.r4.save(update_fields=["application_id", "updated_at"])
    definition = ReportDefinition.objects.create(
        name_bn="ফিটনেস",
        name_en="Fitness",
        dataset="FITNESS",
        columns=["cert_no"],
        filters={},
        period={"period": "30d"},
        created_by=police_inspector,
        organisation=police_inspector.organisation,
    )

    response = api(police_inspector).post(f"{R}saved/{definition.pk}/run/", {}, format="json")

    assert response.status_code == 200, response.content
    assert [row["cert_no"] for row in response.json()["rows"]] == [in_scope_certificate.cert_no]
    export = api(police_inspector).post(
        R + "exports/",
        {"definition_id": str(definition.pk), "format": "CSV"},
        format="json",
    )
    assert export.status_code == 201, export.content
    vehicle_definition = ReportDefinition.objects.create(
        name_bn="যানবাহন",
        name_en="Vehicles",
        dataset="VEHICLES",
        columns=["registration_no"],
        filters={},
        period={"period": "30d"},
        created_by=police_inspector,
        organisation=police_inspector.organisation,
    )
    vehicle_response = api(police_inspector).post(
        f"{R}saved/{vehicle_definition.pk}/run/", {}, format="json"
    )
    assert vehicle_response.status_code == 200, vehicle_response.content
    assert [row["registration_no"] for row in vehicle_response.json()["rows"]] == [
        fleet.r1.registration_no
    ]


def test_fixed_payee_revenue_report_returns_totals(actor, fleet):
    response = api(actor).get(R + "fixed/revenue-by-payee/?period=30d")

    assert response.status_code == 200, response.content
    data = response.json()
    assert data["rows"]
    gross = sum((Decimal(row["gross"]) for row in data["rows"]), Decimal("0"))
    assert data["totals"]["gross"] == f"{gross:.2f}"
    assert data["totals"]["net"] == data["totals"]["gross"]


# ------------------------------------------------------------------ exports


def test_create_export_and_status(actor, object_store):
    Application.objects.create(
        application_no="APP-R-EXP001",
        type="NEW",
        state="APPROVED",
        op_zone=None,
        submitted_at=timezone.now(),
    )
    definition = ReportDefinition.objects.create(
        name_bn="রপ্তানি টেস্ট",
        name_en="Export test",
        dataset="APPLICATIONS",
        columns=["application_no", "state"],
        filters={},
        period={},
        created_by=actor,
        organisation=actor.organisation,
    )
    client = api(actor)
    resp = client.post(
        R + "exports/", {"definition_id": str(definition.pk), "format": "CSV"}, format="json"
    )
    assert resp.status_code == 201, resp.content
    data = resp.json()
    assert data["format"] == "CSV"
    assert data["status"] == "PENDING"
    assert data["created_by"] == str(actor.pk)

    # status endpoint
    resp = client.get(f"{R}exports/{data['id']}/")
    assert resp.status_code == 200
    assert resp.json()["status"] in ("PENDING", "READY")


def test_export_download_requires_ready(actor):
    definition = ReportDefinition.objects.create(
        name_bn="রপ্তানি",
        name_en="Export",
        dataset="APPLICATIONS",
        columns=[],
        filters={},
        period={},
        created_by=actor,
        organisation=actor.organisation,
    )
    export = ReportExport.objects.create(
        definition=definition,
        format="CSV",
        status="PENDING",
        expires_at=timezone.now() + timedelta(days=1),
        created_by=actor,
    )
    resp = api(actor).get(f"{R}exports/{export.pk}/download/")
    assert resp.status_code == 400  # not ready


def test_export_scope_other_user_cannot_download(actor, police_officer):
    definition = ReportDefinition.objects.create(
        name_bn="ব্যক্তিগত",
        name_en="Private",
        dataset="APPLICATIONS",
        columns=[],
        filters={},
        period={},
        created_by=actor,
        organisation=actor.organisation,
    )
    export = ReportExport.objects.create(
        definition=definition,
        format="CSV",
        status="READY",
        expires_at=timezone.now() + timedelta(days=1),
        created_by=actor,
    )
    resp = api(police_officer).get(f"{R}exports/{export.pk}/download/")
    assert resp.status_code == 404


def test_run_definition_scoped_by_division(police_officer, division, offence_type):
    # a case in the officer's division
    EnfCase.objects.create(
        case_no="CASE-2026-000001",
        offence_type=offence_type,
        subject_type="VEHICLE",
        subject_id=uuid4(),
        police_division=division,
        status=CaseStatus.FILED,
        fine_amount=1000,
        filed_by=police_officer,
    )
    definition = ReportDefinition.objects.create(
        name_bn="মামলার তালিকা",
        name_en="Case list",
        dataset="CASES",
        columns=["case_no", "offence_code", "status"],
        filters={},
        period={},
        created_by=police_officer,
        organisation=police_officer.organisation,
    )
    resp = api(police_officer).post(f"{R}saved/{definition.pk}/run/", {}, format="json")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["rows"]) == 1
    assert data["rows"][0]["case_no"] == "CASE-2026-000001"


def test_export_ready_event(actor):
    definition = ReportDefinition.objects.create(
        name_bn="ইভেন্ট টেস্ট",
        name_en="Event test",
        dataset="APPLICATIONS",
        columns=[],
        filters={},
        period={},
        created_by=actor,
        organisation=actor.organisation,
    )
    export = ReportExport.objects.create(
        definition=definition,
        format="CSV",
        status="READY",
        expires_at=timezone.now() + timedelta(days=1),
        created_by=actor,
    )
    events.emit(
        "export.ready",
        payload={
            "export_id": str(export.pk),
            "definition_id": str(definition.pk),
            "definition_name": definition.name_en,
            "format": "CSV",
            "file_id": "file-1",
        },
        actor=actor,
    )
    assert EventLog.objects.filter(code="export.ready", payload__export_id=str(export.pk)).exists()
    context = catalogue.build("export.ready", {"export_id": str(export.pk)})
    assert context is not None
    recipients = audiences.resolve("EVENT_REQUESTER", context)
    assert [recipient.user.pk for recipient in recipients if recipient.user] == [actor.pk]


@pytest.mark.parametrize(("page", "status"), [("page.reports", 200), ("page.users", 403)])
def test_saved_reports_belong_to_the_reports_page(rbac_role_with, page, status):
    """A custom role with the Reports page alone can use the builder behind it."""
    assert api(rbac_role_with(page)).get(f"{R}saved/").status_code == status
