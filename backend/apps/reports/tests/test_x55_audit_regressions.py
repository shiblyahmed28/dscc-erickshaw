"""Regression tests of the Phase X5 audit for the X5.5 manufacturer reports.

Two bugs, both found by the X5 audit and both fixed with it:

**Bug 2 — a Police user read every manufacturer's rows.** ``report.operations`` is a generic
"run fleet and zone reports" permission that the Police roles (``police_inspector``,
``police_countersigner``, ``case_officer``) also hold, so holding it was enough to pass the
permission check, and the scope fell back to "everything". The rows carry the owner's and the
buyer's NID in full, so the Police got every manufacturer's NIDs. The X5.5 prompt asks for the
DSCC and the manufacturers only ("Reports (DSCC, all manufacturers; manufacturer, own only)"),
so a caller outside those two organisations now gets no row at all. The CHASSIS dataset's
X5.5 columns (the ones that carry the NIDs) follow the same rule, while its four earlier
columns stay readable for whoever could read them before.

**Bug 3 — the two sales disagreed.** ``manufacturing.selectors._current_sales`` kept a closed
sale (``is_current = False``) as a fallback, while ``reports.datasets._chassis_extra`` took
only the current one. Clearing the sale code closes the sale without a successor, so the
chassis ↔ registration list showed a sale date and a buyer NID for a chassis that the CHASSIS
dataset showed as unsold. Both take the current sale now.
"""

from datetime import timedelta
from typing import Any

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import pii
from apps.fleet.enums import ChassisApproval, ModelStatus
from apps.fleet.models import ApprovedModel, ChassisMaster, ChassisSale, Manufacturer
from apps.iam.models import Role, User, UserRole
from apps.iam.services import organisations
from apps.licensing import services as licensing

pytestmark = pytest.mark.django_db
R = "/api/v1/reports/"
MODEL_LICENCES = "MODEL_LICENCES"


def api(user: Any = None) -> APIClient:
    client = APIClient()
    if user is not None:
        client.force_authenticate(user)
    return client


@pytest.fixture(autouse=True)
def seeds(db):
    for command in (
        "seed_permissions",
        "seed_roles",
        "seed_rules",
        "seed_fees",
        "seed_policies",
        "seed_settings",
    ):
        call_command(command, verbosity=0)


@pytest.fixture
def admin(admin_user):
    return admin_user


@pytest.fixture
def holder(admin):
    from apps.person.tests.factories import make_person

    return make_person(admin, name_bn="তানভীর আহসান", name_en="TANVIR AHSAN", mobile="01712458790")


def make_company(admin: Any, holder: Any, name: str) -> Manufacturer:
    org = organisations.create_manufacturer_organisation(
        actor=admin, code=name, name_bn=f"{name} লিমিটেড", name_en=f"{name} Limited"
    )
    maker = Manufacturer.objects.create(
        name_bn=f"{name} লিমিটেড", name_en=f"{name} Limited", code=name[:20], organisation=org
    )
    start = timezone.localdate() - timedelta(days=200)
    licensing.issue(
        actor=admin,
        kind="MANUFACTURER",
        holder_person=holder,
        organisation=org,
        subject=maker,
        valid_from=start,
    )
    return maker


@pytest.fixture
def maker(admin, holder):
    return make_company(admin, holder, "Padma")


@pytest.fixture
def model(maker):
    return ApprovedModel.objects.create(
        manufacturer=maker, model_name="পদ্মা বাহন ২", passenger_capacity=2
    )


@pytest.fixture
def company_user(django_user_model):
    def make(email: str, organisation: Any, role: str) -> User:
        user = django_user_model.objects.create_user(
            email, "pw-12345-test", user_type="STAFF", organisation=organisation
        )
        UserRole.objects.create(user=user, role=Role.objects.get(code=role))
        return user

    return make


@pytest.fixture
def boss(company_user, maker):
    return company_user("boss@padma.example", maker.organisation, "manufacturer_admin")


@pytest.fixture
def dscc_staff(company_user):
    from apps.iam.testing import organisation_of_kind

    return company_user("reports@dscc.local", organisation_of_kind("DSCC"), "dscc_admin")


@pytest.fixture
def police_user(company_user):
    """A Police user who holds ``report.operations`` (the Police roles do)."""
    from apps.iam.testing import organisation_of_kind

    return company_user(
        "inspector@police.local", organisation_of_kind("POLICE"), "police_inspector"
    )


@pytest.fixture
def police_viewer(company_user):
    """A Police user who holds ``chassis.view``, so the CHASSIS dataset is readable for them."""
    from apps.iam.testing import organisation_of_kind

    return company_user("viewer@police.local", organisation_of_kind("POLICE"), "police_viewer")


def add_chassis(
    admin: Any,
    maker: Manufacturer,
    model: ApprovedModel,
    chassis_no: str,
    **over: Any,
) -> ChassisMaster:
    defaults = {
        "manufacturer": maker,
        "chassis_no": chassis_no,
        "motor_no": f"MT-{chassis_no}",
        "seat_capacity": model.passenger_capacity,
        "model": model.model_name,
        "approved_model": model,
        "approval_status": ChassisApproval.APPROVED,
    }
    defaults.update(over)
    return ChassisMaster.objects.create(**defaults)


def add_sale(
    chassis: ChassisMaster, buyer_nid: str = "", *, is_current: bool = True
) -> ChassisSale:
    sale = ChassisSale(
        chassis=chassis,
        method="CODE",
        dealer_name="Padma Motors",
        sold_on=timezone.localdate(),
        invoice_no=f"INV-{chassis.chassis_no}",
        is_current=is_current,
    )
    if buyer_nid:
        sale.buyer_nid_encrypted = pii.encrypt(buyer_nid)
        sale.buyer_nid_hash = pii.nid_hash(buyer_nid)
        sale.buyer_nid_last4 = buyer_nid[-4:]
    sale.save()
    return sale


# ------------------------------------------------------------------ bug 2: the Police reach


def test_a_police_user_may_not_reach_the_manufacturer_production_report(
    admin, police_user, maker, model
):
    """``report.operations`` alone is not enough: the report's rows carry the NIDs."""
    add_chassis(admin, maker, model, "CH-POL1")

    response = api(police_user).get(R + "fixed/manufacturer-production/")

    assert response.status_code == 200, response.content
    assert response.json()["rows"] == []


def test_a_police_user_may_not_reach_the_chassis_registration_list(
    admin, police_user, maker, model
):
    """The chassis ↔ registration list carries the owner's and the buyer's NID in full."""
    add_chassis(admin, maker, model, "CH-POL2")

    response = api(police_user).get(R + "fixed/chassis-registrations/")

    assert response.status_code == 200, response.content
    assert response.json()["rows"] == []


def test_a_police_user_may_not_reach_the_model_licences_dataset(admin, police_user, maker, model):
    """The builder's MODEL_LICENCES dataset follows the same audience."""
    from apps.reports.models import ReportDefinition

    definition = ReportDefinition.objects.create(
        name_bn="কোটা",
        name_en="Quota",
        dataset=MODEL_LICENCES,
        columns=["model_name"],
        filters={},
        period={},
        created_by=police_user,
        organisation=police_user.organisation,
    )
    response = api(police_user).post(f"{R}saved/{definition.pk}/run/", {}, format="json")

    assert response.status_code == 200, response.content
    assert response.json()["rows"] == []


def test_the_dscc_and_the_manufacturer_still_see_the_reports(admin, dscc_staff, boss, maker, model):
    """The fix narrows nobody it should not: the two audiences keep their rows."""
    add_chassis(admin, maker, model, "CH-KEEP1")

    for user in (dscc_staff, boss):
        response = api(user).get(R + "fixed/manufacturer-production/")
        assert response.status_code == 200, response.content
        assert [r["model_name"] for r in response.json()["rows"]] == [model.model_name]

        response = api(user).get(R + "fixed/chassis-registrations/")
        assert response.status_code == 200, response.content
        assert [r["chassis_no"] for r in response.json()["rows"]] == ["CH-KEEP1"]


# ------------------------------------------------------------------ bug 5: the manufacturer scope


def test_a_manufacturer_scope_reaches_its_manufacturer(company_user, maker, model, admin):
    """A MANUFACTURER scope holds the organisation's id, so it must reach that manufacturer.

    The reports filtered ``Manufacturer.pk__in`` with the scope's ids, but a MANUFACTURER scope
    holds *organisation* ids (the scope validator in ``iam/apps.py`` checks them against
    ``Organisation``). The officer with such a scope therefore saw nothing at all."""
    from apps.iam.enums import ScopeType
    from apps.iam.testing import organisation_of_kind

    user = company_user("scoped@dscc.local", organisation_of_kind("DSCC"), "officer")
    assignment = UserRole.objects.get(user=user)
    assignment.scope_type = ScopeType.MANUFACTURER.value
    assignment.scope_ids = [maker.organisation_id]
    assignment.save(update_fields=["scope_type", "scope_ids"])

    add_chassis(admin, maker, model, "CH-SCOPE1")

    response = api(user).get(R + "fixed/manufacturer-production/")

    assert response.status_code == 200, response.content
    assert [r["model_name"] for r in response.json()["rows"]] == [model.model_name]

    response = api(user).get(R + "fixed/chassis-registrations/")

    assert response.status_code == 200, response.content
    assert [r["chassis_no"] for r in response.json()["rows"]] == ["CH-SCOPE1"]


def test_a_manufacturer_scope_reaches_the_chassis_dataset(company_user, maker, model, admin):
    """The CHASSIS dataset's manufacturer scope is the organisation's id as well."""
    from apps.iam.enums import ScopeType
    from apps.iam.testing import organisation_of_kind
    from apps.reports import datasets

    user = company_user("scoped2@dscc.local", organisation_of_kind("DSCC"), "officer")
    assignment = UserRole.objects.get(user=user)
    assignment.scope_type = ScopeType.MANUFACTURER.value
    assignment.scope_ids = [maker.organisation_id]
    assignment.save(update_fields=["scope_type", "scope_ids"])

    add_chassis(admin, maker, model, "CH-SCOPE2")

    rows = datasets.rows_chassis(user, {})
    assert [r["chassis_no"] for r in rows] == ["CH-SCOPE2"]


def test_a_police_user_keeps_the_chassis_columns_the_dataset_had_before_x55(
    admin, police_viewer, maker, model
):
    """The CHASSIS dataset's four original columns stay readable; the NID columns do not."""
    chassis = add_chassis(admin, maker, model, "CH-POL3")
    add_sale(chassis, "1234567890")

    from apps.reports.models import ReportDefinition

    definition = ReportDefinition.objects.create(
        name_bn="চেসিস",
        name_en="Chassis",
        dataset="CHASSIS",
        columns=["chassis_no", "make", "model", "status", "owner_nid", "buyer_nid"],
        filters={},
        period={},
        created_by=police_viewer,
        organisation=police_viewer.organisation,
    )
    response = api(police_viewer).post(f"{R}saved/{definition.pk}/run/", {}, format="json")

    assert response.status_code == 200, response.content
    rows = response.json()["rows"]
    assert rows, "the Police may still read the four columns the dataset had before X5.5"
    for row in rows:
        assert row["owner_nid"] == ""
        assert row["buyer_nid"] == ""


def test_the_dscc_still_sees_the_nid_columns_of_the_chassis_dataset(
    admin, dscc_staff, maker, model
):
    """The gate takes nothing away from the DSCC: the NIDs are shown in full (Revision X §3)."""
    from apps.reports import datasets

    chassis = add_chassis(admin, maker, model, "CH-DSCC1")
    add_sale(chassis, "1234567890")

    row = next(r for r in datasets.rows_chassis(dscc_staff, {}) if r["chassis_no"] == "CH-DSCC1")
    assert row["buyer_nid"] == "1234567890"


# ------------------------------------------------------------------ bug 3: the closed sale


def test_a_closed_sale_is_not_a_sale(admin, dscc_staff, maker, model):
    """Clearing the sale code closes the sale without a successor: the chassis is unsold again.

    The chassis ↔ registration list and the CHASSIS dataset must agree: no sale date and no
    buyer NID for a chassis whose only sale is closed."""
    chassis = add_chassis(admin, maker, model, "CH-CL1")
    add_sale(chassis, "1234567890")
    # the sale is closed: the chassis was released and the code was cleared
    ChassisSale.objects.filter(chassis=chassis).update(is_current=False)

    response = api(dscc_staff).get(R + "fixed/chassis-registrations/")

    assert response.status_code == 200, response.content
    row = next(r for r in response.json()["rows"] if r["chassis_no"] == "CH-CL1")
    assert row["sale_date"] is None
    assert row["buyer_nid"] == ""


def test_the_list_and_the_dataset_agree_about_a_closed_sale(admin, dscc_staff, maker, model):
    """The two places that show the sale show the same sale."""
    chassis = add_chassis(admin, maker, model, "CH-CL2")
    add_sale(chassis, "1234567890")
    ChassisSale.objects.filter(chassis=chassis).update(is_current=False)

    from apps.reports.datasets import rows_chassis

    response = api(dscc_staff).get(R + "fixed/chassis-registrations/")
    listed = next(r for r in response.json()["rows"] if r["chassis_no"] == "CH-CL2")
    row = next(r for r in rows_chassis(dscc_staff, {}) if r["chassis_no"] == "CH-CL2")

    assert listed["sale_date"] == row["sale_date"]
    assert listed["buyer_nid"] == row["buyer_nid"]
    assert listed["sale_date"] is None
    assert listed["buyer_nid"] == ""


def test_a_current_sale_is_still_shown(admin, dscc_staff, maker, model):
    """The fix takes nothing away from a chassis that is really sold."""
    chassis = add_chassis(admin, maker, model, "CH-CL3")
    add_sale(chassis, "1234567890")

    response = api(dscc_staff).get(R + "fixed/chassis-registrations/")

    assert response.status_code == 200, response.content
    row = next(r for r in response.json()["rows"] if r["chassis_no"] == "CH-CL3")
    assert row["sale_date"] == timezone.localdate().isoformat()
    assert row["buyer_nid"] == "1234567890"


# ------------------------------------------------------------------ bug 6: the model status


def test_the_production_row_carries_the_model_status(dscc_staff, maker, model):
    """A withdrawn model and an approved one are not the same row.

    ``manufacturing.selectors.model_production`` emitted the model's own status, but neither the
    MODEL_LICENCES dataset nor the fixed report showed it, so a withdrawn model looked exactly
    like an approved one. The model's status is now a column of both."""
    model.status = ModelStatus.WITHDRAWN
    model.save(update_fields=["status"])

    response = api(dscc_staff).get(R + "fixed/manufacturer-production/")

    assert response.status_code == 200, response.content
    row = next(r for r in response.json()["rows"] if r["model_name"] == model.model_name)
    assert row["model_status"] == ModelStatus.WITHDRAWN


def test_the_model_status_is_a_column_of_the_model_licences_dataset(dscc_staff, maker, model):
    """The builder's dataset shows the model's status too, and may filter by it."""
    from apps.reports import datasets

    model.status = ModelStatus.REJECTED
    model.save(update_fields=["status"])

    rows = datasets.rows_model_licences(dscc_staff, {})
    row = next(r for r in rows if r["model_name"] == model.model_name)
    assert row["model_status"] == ModelStatus.REJECTED
    assert "model_status" in datasets.column_ids("MODEL_LICENCES")


def test_the_model_status_filter_narrows_the_rows(dscc_staff, maker, model):
    """The filter really narrows: only the rows of that model status come back.

    Two models of the same manufacturer, one approved and one withdrawn. The licence status is
    the same for both (both have no licence), so only the model's own status tells them apart."""
    withdrawn = ApprovedModel.objects.create(
        manufacturer=maker, model_name="পদ্মা বাহন ৩", passenger_capacity=2
    )
    withdrawn.status = ModelStatus.WITHDRAWN
    withdrawn.save(update_fields=["status"])

    from apps.reports import datasets

    rows = datasets.rows_model_licences(
        dscc_staff, {"filters": {"model_status": ModelStatus.WITHDRAWN}}
    )

    assert [r["model_name"] for r in rows] == [withdrawn.model_name]


def test_the_model_status_filter_is_accepted_only_where_it_applies(dscc_staff, maker, model):
    """The new filter is accepted where the dataset carries it, and the run really narrows.

    A filter the dataset does not carry is refused, never ignored (ADR-X46). The model's own
    status is now carried, so the filter is accepted and the rows it keeps are the rows of that
    model status."""
    from apps.reports.models import ReportDefinition

    model.status = ModelStatus.WITHDRAWN
    model.save(update_fields=["status"])

    definition = ReportDefinition.objects.create(
        name_bn="কোটা",
        name_en="Quota",
        dataset=MODEL_LICENCES,
        columns=["model_name", "model_status"],
        filters={"model_status": ModelStatus.WITHDRAWN},
        period={},
        created_by=dscc_staff,
        organisation=dscc_staff.organisation,
    )
    response = api(dscc_staff).post(f"{R}saved/{definition.pk}/run/", {}, format="json")

    assert response.status_code == 200, response.content
    body = response.json()
    assert "model_status" in body["columns"]
    assert [r["model_status"] for r in body["rows"]] == [ModelStatus.WITHDRAWN]


def test_a_zone_filter_is_still_refused_for_the_production_rows(dscc_staff, maker, model):
    """The new filter does not open the door to the filters the dataset never carried.

    A production row is a model, not a place: it has no zone and no ward, so a filter on them
    is refused at run time (422 ``REPORT_FILTER_UNSUPPORTED``), never ignored."""
    from apps.reports.models import ReportDefinition

    definition = ReportDefinition.objects.create(
        name_bn="কোটা",
        name_en="Quota",
        dataset=MODEL_LICENCES,
        columns=["model_name"],
        filters={"op_zone": "1"},
        period={},
        created_by=dscc_staff,
        organisation=dscc_staff.organisation,
    )
    response = api(dscc_staff).post(f"{R}saved/{definition.pk}/run/", {}, format="json")

    assert response.status_code == 422, response.content
    assert response.json()["code"] == "REPORT_FILTER_UNSUPPORTED"


def test_the_chassis_registration_rows_cost_the_same_queries_for_one_or_many(admin, maker, model):
    """The report took 3 s for 1,041 rows: owner, garage and ward were read once per row."""
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    from apps.fleet.models import ChassisMaster, Manufacturer, VehicleGarage
    from apps.fleet.tests.factories import make_garage, make_ward, make_zone
    from apps.manufacturing import selectors
    from apps.person.tests.factories import make_person

    from .conftest import make_registration

    zone = make_zone()
    ward = make_ward(1, zone)
    garage = make_garage(ward)

    def add(number: str) -> None:
        chassis = add_chassis(admin, maker, model, number)
        owner = make_person(admin, name_en=f"OWNER {number}")
        vehicle = make_registration(owner, zone).vehicle
        VehicleGarage.objects.create(vehicle=vehicle, garage=garage, period=("2026-01-01", None))
        ChassisMaster.objects.filter(pk=chassis.pk).update(used_by_vehicle=vehicle, status="USED")

    def cost() -> int:
        with CaptureQueriesContext(connection) as seen:
            rows = selectors.chassis_registrations(Manufacturer.objects.filter(pk=maker.pk))
        assert all(r["ward"] == ward.number for r in rows)
        assert all(r["owner_name"] == f"OWNER {r['chassis_no']}" for r in rows)
        return len(seen)

    add("CH-Q1")
    one = cost()
    add("CH-Q2")
    add("CH-Q3")
    assert cost() == one
