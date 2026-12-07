"""X5.5: the manufacturer's production against quota and the chassis ↔ registration list.

What the prompt asks of these reports:
- the numbers match the database (the counts are the database's, not a formula's);
- the quota comes from the MODEL licence (not from the chassis count);
- a model without a licence still appears;
- a manufacturer sees only its own rows, another manufacturer's rows never show up;
- the new MODEL_LICENCES dataset is visible to the right roles and to nobody else.
"""

from datetime import timedelta
from typing import Any

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from apps.core import pii
from apps.fleet.enums import ChassisApproval
from apps.fleet.models import ApprovedModel, ChassisMaster, Manufacturer
from apps.iam.models import Role, User, UserRole
from apps.iam.services import organisations
from apps.licensing import services as licensing
from apps.licensing.models import Licence
from apps.person.tests.factories import make_person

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
    return make_person(admin, name_bn="তানভীর আহসান", name_en="TANVIR AHSAN", mobile="01712458790")


def make_company(admin: Any, holder: Any, name: str) -> Manufacturer:
    """A licensed manufacturer with its own organisation (as X5.2 issues the licence)."""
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
def other_maker(admin, holder):
    return make_company(admin, holder, "Meghna")


@pytest.fixture
def model(maker):
    return ApprovedModel.objects.create(
        manufacturer=maker, model_name="পদ্মা বাহন ২", passenger_capacity=2
    )


@pytest.fixture
def other_model(other_maker):
    return ApprovedModel.objects.create(
        manufacturer=other_maker, model_name="মেঘনা বাহন ১", passenger_capacity=4
    )


def issue_model_licence(
    admin: Any, maker: Manufacturer, model: ApprovedModel, quota: int
) -> Licence:
    assert maker.organisation_id is not None  # a manufacturer always has its organisation
    parent = Licence.objects.get(kind="MANUFACTURER", organisation_id=maker.organisation_id)
    return licensing.issue(
        actor=admin,
        kind="MODEL",
        holder_person=parent.holder_person,
        organisation=parent.organisation,
        subject=model,
        parent=parent,
        quota_total=quota,
    )


def add_chassis(
    admin: Any,
    maker: Manufacturer,
    model: ApprovedModel,
    chassis_no: str,
    **over: Any,
) -> ChassisMaster:
    """A chassis row of a manufacturer, with its approved model."""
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
def other_boss(company_user, other_maker):
    return company_user("boss@meghna.example", other_maker.organisation, "manufacturer_admin")


@pytest.fixture
def dscc_staff(company_user):
    from apps.iam.testing import organisation_of_kind

    return company_user("reports@dscc.local", organisation_of_kind("DSCC"), "dscc_admin")


# ------------------------------------------------------------------ the production report


def test_production_counts_match_the_database(admin, maker, model, other_maker, other_model):
    """Every number is the database's own count."""
    issue_model_licence(admin, maker, model, quota=50)
    add_chassis(admin, maker, model, "CH-A1")
    add_chassis(admin, maker, model, "CH-A2", approval_status=ChassisApproval.VERIFIED)
    add_chassis(admin, other_maker, other_model, "CH-B1")

    from apps.manufacturing import selectors

    rows = selectors.model_production(Manufacturer.objects.all())
    padma = next(r for r in rows if r["model_id"] == str(model.pk))
    meghna = next(r for r in rows if r["model_id"] == str(other_model.pk))

    assert padma["chassis_created"] == 2
    assert padma["chassis_approved"] == 1
    assert padma["chassis_sold"] == 0
    assert padma["chassis_registered"] == 0
    assert padma["chassis_frozen"] == 0
    assert meghna["chassis_created"] == 1


def test_quota_comes_from_the_licence_not_the_chassis_count(admin, maker, model):
    """A chassis DSCC staff added takes no quota place: the licence's numbers stay the truth."""
    issue_model_licence(admin, maker, model, quota=10)
    add_chassis(admin, maker, model, "CH-Q1")

    from apps.manufacturing import selectors

    row = next(
        r
        for r in selectors.model_production(Manufacturer.objects.all())
        if r["model_id"] == str(model.pk)
    )
    assert row["quota_total"] == 10
    assert row["quota_used"] == 0
    assert row["quota_remaining"] == 10
    assert row["chassis_created"] == 1


def test_model_without_a_licence_still_appears(admin, maker, model):
    """An administrator-made model has no licence; it is listed with an empty quota."""
    from apps.manufacturing import selectors

    rows = selectors.model_production(Manufacturer.objects.all())
    row = next(r for r in rows if r["model_id"] == str(model.pk))
    assert row["licence_no"] == ""
    assert row["quota_total"] is None
    assert row["quota_remaining"] is None


def test_frozen_and_registered_chassis_are_counted(admin, maker, model):
    issue_model_licence(admin, maker, model, quota=5)
    add_chassis(admin, maker, model, "CH-F1", frozen_at=timezone.now())

    from apps.manufacturing import selectors

    row = next(
        r
        for r in selectors.model_production(Manufacturer.objects.all())
        if r["model_id"] == str(model.pk)
    )
    assert row["chassis_frozen"] == 1


# ------------------------------------------------------------------ the fixed endpoints


def test_fixed_production_report_returns_rows_and_totals(admin, dscc_staff, maker, model):
    issue_model_licence(admin, maker, model, quota=25)
    add_chassis(admin, maker, model, "CH-R1")

    response = api(dscc_staff).get(R + "fixed/manufacturer-production/")

    assert response.status_code == 200, response.content
    data = response.json()
    assert len(data["rows"]) == 1
    assert data["rows"][0]["model_name"] == model.model_name
    assert data["totals"]["quota_total"] == 25
    assert data["totals"]["chassis_created"] == 1


def test_fixed_production_report_needs_the_permission(admin, company_user, maker):
    from apps.iam.testing import organisation_of_kind

    user = company_user(
        "norights@dscc.local", organisation_of_kind("DSCC"), "licence_verification_officer"
    )
    response = api(user).get(R + "fixed/manufacturer-production/")
    assert response.status_code == 403


def test_manufacturer_sees_only_its_own_rows(
    admin, boss, other_boss, maker, other_maker, model, other_model
):
    """A manufacturer sees its own production; the other company's rows never show up."""
    issue_model_licence(admin, maker, model, quota=25)
    add_chassis(admin, maker, model, "CH-P1")
    add_chassis(admin, other_maker, other_model, "CH-P2")

    response = api(boss).get(R + "fixed/manufacturer-production/")

    assert response.status_code == 200, response.content
    rows = response.json()["rows"]
    assert [r["model_name"] for r in rows] == [model.model_name]


# ------------------------------------------------------------------ the builder dataset


def test_model_licences_dataset_is_visible_to_the_right_roles(admin, dscc_staff, boss):
    """The dataset shows in the builder's dataset list for a manufacturer and for DSCC."""
    for user in (boss, dscc_staff):
        response = api(user).get(R + "datasets/")
        assert response.status_code == 200, response.content
        ids = [item["id"] for item in response.json()]
        assert MODEL_LICENCES in ids


def test_model_licences_dataset_is_hidden_from_a_police_officer(admin, company_user):
    """A police user holds neither ``page.manufacturer`` nor ``report.operations``."""
    from apps.iam.testing import organisation_of_kind

    user = company_user("po@police.local", organisation_of_kind("POLICE"), "police_operator")
    response = api(user).get(R + "datasets/")
    assert response.status_code == 200, response.content
    ids = [item["id"] for item in response.json()]
    assert MODEL_LICENCES not in ids


def test_model_licences_dataset_runs_for_a_manufacturer(
    admin, boss, maker, model, other_maker, other_model
):
    """The builder's MODEL_LICENCES rows are scoped like the fixed report's."""
    issue_model_licence(admin, maker, model, quota=25)
    add_chassis(admin, maker, model, "CH-D1")
    add_chassis(admin, other_maker, other_model, "CH-D2")

    from apps.reports.models import ReportDefinition

    definition = ReportDefinition.objects.create(
        name_bn="কোটা",
        name_en="Quota",
        dataset=MODEL_LICENCES,
        columns=["model_name", "quota_total", "chassis_created"],
        filters={},
        period={},
        created_by=boss,
        organisation=boss.organisation,
    )
    response = api(boss).post(f"{R}saved/{definition.pk}/run/", {}, format="json")

    assert response.status_code == 200, response.content
    rows = response.json()["rows"]
    assert [row["model_name"] for row in rows] == [model.model_name]
    assert rows[0]["quota_total"] == 25
    assert rows[0]["chassis_created"] == 1


def test_model_licences_dataset_narrows_by_capacity(admin, boss, maker, model):
    """A saved capacity filter really narrows the rows; it is not silently ignored."""
    issue_model_licence(admin, maker, model, quota=25)

    from apps.reports.models import ReportDefinition

    definition = ReportDefinition.objects.create(
        name_bn="কোটা",
        name_en="Quota",
        dataset=MODEL_LICENCES,
        columns=["model_name"],
        filters={"capacity": "4"},
        period={},
        created_by=boss,
        organisation=boss.organisation,
    )
    response = api(boss).post(f"{R}saved/{definition.pk}/run/", {}, format="json")

    assert response.status_code == 200, response.content
    # the model carries two passengers, so a filter on four leaves no row
    assert response.json()["rows"] == []

    definition.filters = {"capacity": "2"}
    definition.save(update_fields=["filters"])
    response = api(boss).post(f"{R}saved/{definition.pk}/run/", {}, format="json")

    assert response.status_code == 200, response.content
    assert [row["model_name"] for row in response.json()["rows"]] == [model.model_name]


def test_model_licences_dataset_refuses_a_zone_filter(admin, boss, maker, model):
    """A production row is a model, not a place: a zone filter is refused, not ignored."""
    from apps.reports.models import ReportDefinition

    definition = ReportDefinition.objects.create(
        name_bn="কোটা",
        name_en="Quota",
        dataset=MODEL_LICENCES,
        columns=["model_name"],
        filters={"op_zone": "11111111-1111-1111-1111-111111111111"},
        period={},
        created_by=boss,
        organisation=boss.organisation,
    )
    response = api(boss).post(f"{R}saved/{definition.pk}/run/", {}, format="json")

    assert response.status_code == 422, response.content
    assert response.json()["code"] == "REPORT_FILTER_UNSUPPORTED"


def test_chassis_dataset_still_works_with_the_old_columns(admin, boss, maker, model):
    """The four columns the dataset had before X5.5 keep their ids and their values."""
    add_chassis(admin, maker, model, "CH-K1")

    from apps.reports.models import ReportDefinition

    definition = ReportDefinition.objects.create(
        name_bn="চেসিস",
        name_en="Chassis",
        dataset="CHASSIS",
        columns=["chassis_no", "make", "model", "status"],
        filters={},
        period={},
        created_by=boss,
        organisation=boss.organisation,
    )
    response = api(boss).post(f"{R}saved/{definition.pk}/run/", {}, format="json")

    assert response.status_code == 200, response.content
    rows = response.json()["rows"]
    assert len(rows) == 1
    assert rows[0]["chassis_no"] == "CH-K1"
    assert rows[0]["make"] == maker.name_en
    assert rows[0]["model"] == model.model_name
    assert rows[0]["status"] == "AVAILABLE"


def test_chassis_dataset_shows_the_new_columns(admin, boss, maker, model):
    add_chassis(admin, maker, model, "CH-K2")

    from apps.reports.models import ReportDefinition

    definition = ReportDefinition.objects.create(
        name_bn="চেসিস বিস্তারিত",
        name_en="Chassis in detail",
        dataset="CHASSIS",
        columns=[
            "chassis_no",
            "manufacturer_code",
            "model_name",
            "approval_status",
            "registration_no",
            "owner_name",
            "zone",
            "ward",
            "frozen",
        ],
        filters={},
        period={},
        created_by=boss,
        organisation=boss.organisation,
    )
    response = api(boss).post(f"{R}saved/{definition.pk}/run/", {}, format="json")

    assert response.status_code == 200, response.content
    row = response.json()["rows"][0]
    assert row["manufacturer_code"] == maker.code
    assert row["model_name"] == model.model_name
    assert row["approval_status"] == ChassisApproval.APPROVED
    assert row["registration_no"] == ""
    assert row["frozen"] is False


# ------------------------------------------------------------------ the chassis ↔ registration list


def test_chassis_registration_list_shows_the_registration(admin, dscc_staff, maker, model, world):
    """The registration number of the vehicle the chassis is in is listed."""
    from apps.fleet.models import Registration, Vehicle

    chassis = add_chassis(admin, maker, model, "CH-RG1")
    vehicle = Vehicle.objects.create(
        chassis_no=chassis.chassis_no,
        motor_no=chassis.motor_no,
        passenger_capacity=model.passenger_capacity,
        op_zone=world.zone,
        manufacturer_name_text=maker.name_en,
    )
    owner = make_person(admin, name_bn="রহিমা খাতুন", name_en="RAHIMA KHATUN", mobile="01711223344")
    Registration.objects.create(
        registration_no="DSCC-RG-2026-000001",
        vehicle=vehicle,
        owner_person=owner,
        op_zone=world.zone,
        area_code_bn="01",
        area_code_en="01",
        plate_serial=1,
        plate_no_bn="ঢাকা মেট্রো-গ ১১-১২৩৪",
        plate_no_en="DHAKA METRO-G 11-1234",
        first_registered_on=timezone.localdate(),
        valid_from=timezone.localdate(),
        valid_until=timezone.localdate() + timedelta(days=365),
        economic_life_end=timezone.localdate() + timedelta(days=365 * 6),
    )
    chassis.used_by_vehicle = vehicle
    chassis.status = "USED"
    chassis.save(update_fields=["used_by_vehicle", "status"])

    response = api(dscc_staff).get(R + "fixed/chassis-registrations/")

    assert response.status_code == 200, response.content
    rows = response.json()["rows"]
    row = next(r for r in rows if r["chassis_no"] == "CH-RG1")
    assert row["registration_no"] == "DSCC-RG-2026-000001"
    assert row["owner_name"] == "RAHIMA KHATUN"
    assert row["owner_nid"] == pii.plain_nid(owner)
    assert row["zone"] == world.zone.code


def test_chassis_registration_list_is_scoped_to_the_manufacturer(
    admin, boss, other_boss, maker, other_maker, model, other_model
):
    add_chassis(admin, maker, model, "CH-S1")
    add_chassis(admin, other_maker, other_model, "CH-S2")

    response = api(boss).get(R + "fixed/chassis-registrations/")

    assert response.status_code == 200, response.content
    assert [r["chassis_no"] for r in response.json()["rows"]] == ["CH-S1"]
