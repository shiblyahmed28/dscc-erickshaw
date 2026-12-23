# ruff: noqa: F811
"""G-018: every refusal of the report exports has a test that fails if the check is removed."""

from types import SimpleNamespace

import pytest

from apps.core.tests.refusals import refused
from apps.iam.tests.conftest import make_actor, rbac  # noqa: F401  (fixtures)
from apps.reports import datasets, services

pytestmark = pytest.mark.django_db
KEY = "revenue-summary"


@pytest.mark.parametrize("create", [services.generate_fixed_export, services.create_fixed_export])
def test_an_unknown_report_and_a_report_the_user_may_not_run(django_user_model, create):
    nobody = django_user_model.objects.create_user("g018@dscc.local", user_type="STAFF")
    unknown = {"report_key": "no-such", "actor": nobody, "fmt": "CSV"}
    refused("REPORT_DEFINITION_NOT_FOUND", create, **unknown)
    refused("REPORT_FORBIDDEN", create, report_key=KEY, actor=nobody, fmt="CSV")


def definition(**over):
    values = {
        "dataset": next(iter(datasets._COLUMN_IDS)),
        "columns": [],
        "filters": {},
        "period": {},
    }
    return SimpleNamespace(**{**values, **over})


def test_a_saved_report_cannot_name_a_column_the_dataset_lacks(make_actor):
    actor = make_actor("super_admin")
    bad = definition(columns=["no_such_column"])
    refused("INVALID_COLUMN", services.generate_export, definition=bad, actor=actor, fmt="CSV")


def test_an_export_over_the_row_limit_is_refused(make_actor, monkeypatch):
    actor = make_actor("super_admin")
    monkeypatch.setattr(datasets, "EXPORT_MAX_ROWS", 1)
    monkeypatch.setattr(datasets, "run_definition", lambda *a, **k: [{}, {}])
    refused(
        "REPORT_TOO_LARGE",
        services.generate_export,
        definition=definition(),
        actor=actor,
        fmt="CSV",
    )


def test_only_xlsx_csv_and_pdf_can_be_written(make_actor):
    refused(
        "UNKNOWN_EXPORT_FORMAT",
        services._write_export,
        rows=[],
        columns=(),
        headings=[],
        title_bn="ক",
        title_en="A",
        fmt="DOC",
        actor=make_actor("super_admin"),
    )
