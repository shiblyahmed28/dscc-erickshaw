# ruff: noqa: F811  (fixtures are imported and used by name)
"""X13.5: the chips report: allocated, installed and verified chips per manufacturer and model,
against the model's quota."""

import pytest

from apps.reports import catalogue, filters
from apps.tags.tests.test_chips import (  # noqa: F401  (fixtures and helpers)
    acme,
    admin,
    dscc,
    install,
    model_of,
    received,
    stock,
    three,
    user,
)

pytestmark = pytest.mark.django_db


def run(user_):
    return catalogue.run("tag-chips", user_, filters.parse({"period": "30d"}))


def test_the_report_counts_allocated_installed_and_verified_chips_against_the_quota(
    dscc, admin, acme, user, three, stock, grant
):
    grant(admin, "report.operations", "page.manufacturer")
    allocation = received(dscc, user, acme, model_of(admin, acme), quantity=3)
    first = allocation.lines.order_by("chassis_no").first()
    install(user, acme, first)
    out = run(admin)
    row = next(r for r in out["rows"] if r["manufacturer_code"] == acme.code)
    assert row["quota_total"] == three.quota_total
    assert (row["chips_allocated"], row["chips_handed_over"]) == (3, 3)
    assert (row["chips_installed"], row["chips_waiting"]) == (1, 2)
    assert row["chips_verified"] == 1  # the first tap that installed it was a genuine answer
    assert out["totals"]["chips_allocated"] == 3 and out["totals"]["chips_installed"] == 1


def test_a_manufacturer_sees_only_its_own_chips(dscc, admin, acme, user, three, stock):
    received(dscc, user, acme, model_of(admin, acme), quantity=2)
    mine = run(user)
    assert {r["manufacturer_code"] for r in mine["rows"]} == {acme.code}
    assert mine["totals"]["chips_allocated"] == 2
