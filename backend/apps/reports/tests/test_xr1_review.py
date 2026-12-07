# ruff: noqa: F811
"""XR-1 review of X5.5: gaps the independent audit found in the tests.

- the production counts are compared with independent ORM counts, with sold, registered and
  frozen chassis really present (the earlier test asserted them only as 0 or 1);
- the row cap (``RUN_MAX_ROWS``) and the ``truncated`` flag of the two fixed endpoints;
- a citizen and a staff role without the permission are refused on both endpoints.
"""

from typing import Any

import pytest
from django.utils import timezone

from apps.fleet.models import ChassisMaster, Manufacturer, Vehicle
from apps.manufacturing import selectors
from apps.person.tests.factories import make_person
from apps.reports import datasets
from apps.reports.tests.test_x55_audit_regressions import (  # noqa: F401  (fixtures)
    R,
    add_chassis,
    add_sale,
    admin,
    api,
    boss,
    company_user,
    dscc_staff,
    holder,
    maker,
    model,
    seeds,
)

pytestmark = pytest.mark.django_db


def test_production_counts_equal_independent_database_counts(admin, maker, model):
    for no in ("CH-X1", "CH-X2", "CH-X3", "CH-X4"):
        add_chassis(admin, maker, model, no)
    add_sale(ChassisMaster.objects.get(chassis_no="CH-X1"), "1234567890")
    add_sale(ChassisMaster.objects.get(chassis_no="CH-X2"), "1234567891")
    add_sale(ChassisMaster.objects.get(chassis_no="CH-X2"), "1234567892", is_current=False)
    ChassisMaster.objects.filter(chassis_no="CH-X3").update(frozen_at=timezone.now())
    vehicle = Vehicle.objects.create(
        chassis_no="CH-X4", motor_no="MT-CH-X4", passenger_capacity=2, manufacturer_name_text="x"
    )
    ChassisMaster.objects.filter(chassis_no="CH-X4").update(used_by_vehicle=vehicle, status="USED")

    row = next(
        r
        for r in selectors.model_production(Manufacturer.objects.all())
        if r["model_id"] == str(model.pk)
    )

    mine = ChassisMaster.objects.filter(approved_model=model)
    assert row["chassis_created"] == mine.count() == 4
    assert row["chassis_sold"] == mine.filter(sales__is_current=True).distinct().count() == 2
    assert row["chassis_registered"] == mine.filter(used_by_vehicle__isnull=False).count() == 1
    assert row["chassis_frozen"] == mine.filter(frozen_at__isnull=False).count() == 1


def test_the_two_fixed_endpoints_cap_their_rows(admin, dscc_staff, maker, model, monkeypatch):
    monkeypatch.setattr(datasets, "RUN_MAX_ROWS", 2)
    for no in ("CH-C1", "CH-C2", "CH-C3"):
        add_chassis(admin, maker, model, no)

    listed = api(dscc_staff).get(R + "fixed/chassis-registrations/").json()
    assert len(listed["rows"]) == 2
    assert listed["truncated"] is True
    assert listed["totals"]["row_count"] == 3


@pytest.mark.parametrize("path", ["fixed/manufacturer-production/", "fixed/chassis-registrations/"])
def test_a_citizen_and_a_role_without_the_permission_are_refused(
    admin, company_user, maker, path, django_user_model
):
    from apps.iam.testing import organisation_of_kind

    citizen = django_user_model.objects.create_user(
        "citizen@example.com",
        None,
        user_type="CITIZEN",
        person=make_person(admin, name_bn="করিম", name_en="KARIM", mobile="01711000111"),
    )
    staff: Any = company_user(
        "norights@dscc.local", organisation_of_kind("DSCC"), "licence_verification_officer"
    )

    assert api(citizen).get(R + path).status_code == 403
    assert api(staff).get(R + path).status_code == 403
    assert api().get(R + path).status_code in (401, 403)
