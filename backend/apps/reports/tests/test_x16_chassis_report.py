# ruff: noqa: F811  (fixtures are imported and used by name)
"""X16: the report of applications whose chassis is not in the system."""

import pytest

from apps.core import settings_store
from apps.reports import catalogue, filters
from apps.workflow.tests.test_chassis_selection import a_chassis, pick, submit
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_x16_unknown_chassis import typed

pytestmark = pytest.mark.django_db


def run(user, **params):
    return catalogue.run("chassis-not-in-system", user, filters.parse({"period": "30d", **params}))


def test_the_report_lists_only_the_typed_chassis_and_what_was_typed(world, person):
    settings_store.save_current(
        "CHASSIS_ALLOW_UNKNOWN", True, group="chassis", actor=None, reason="test"
    )
    submit(world, pick(a_chassis(world, "RPT-1001", "RPT-M1001")))
    filed = submit(world, typed(chassis_no="RPT-2001", motor_no="RPT-M2001"))
    admin = person("super_admin", scope="ALL")
    out = run(admin)
    assert [r["application_no"] for r in out["rows"]] == [filed.application_no]
    row = out["rows"][0]
    assert row["chassis_no"] == "RPT-2001" and row["manufacturer_text"] == "Local Maker"
    assert row["model_name"] == "LM-1" and row["decision"] == "" and row["in_master_now"] is False
    assert out["totals"]["undecided"] == 1 and out["totals"]["row_count"] == 1
    assert run(admin, status="REJECTED")["rows"] == []  # the state filter narrows it
