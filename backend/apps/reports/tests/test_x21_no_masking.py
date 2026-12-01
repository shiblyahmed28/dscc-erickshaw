"""X2.1 (ADR-X01): the OWNERS report and its CSV and XLSX exports show the owner's NID in full."""

import io

import pytest
from openpyxl import load_workbook

from apps.core import pii
from apps.person.models import Person
from apps.reports import datasets, services
from apps.reports.models import ReportDefinition
from apps.reports.tests.conftest import fleet  # noqa: F401
from apps.reports.tests.test_builder import (  # noqa: F401  (fixtures and helpers)
    actor,
    object_store,
    seeds,
)
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401

pytestmark = pytest.mark.django_db

COLUMNS = ["name_en", "nid", "zone"]


def _definition(user):
    return ReportDefinition.objects.create(
        name_bn="মালিক",
        name_en="Owners",
        dataset="OWNERS",
        columns=COLUMNS,
        filters={},
        period={},
        created_by=user,
        organisation=user.organisation,
    )


def _owner_nids(rows):
    named = {r["name_en"] for r in rows}
    return {pii.plain_nid(p) for p in Person.objects.filter(name_en__in=named) if p.has_nid}


def test_the_owners_dataset_has_a_full_nid_column(actor, fleet):  # noqa: F811
    assert "nid" in datasets.column_ids("OWNERS")
    rows = datasets.run_definition({"dataset": "OWNERS", "columns": COLUMNS}, actor)
    assert rows and all(len(r["nid"]) in (10, 13, 17) for r in rows if r["nid"])
    assert {r["nid"] for r in rows if r["nid"]} == _owner_nids(rows)


@pytest.mark.parametrize("fmt", ["CSV", "XLSX"])
def test_csv_and_xlsx_exports_carry_the_full_nid(actor, fleet, object_store, fmt):  # noqa: F811
    file = services.generate_export(definition=_definition(actor), actor=actor, fmt=fmt)
    data = object_store[file.object_key]
    if fmt == "CSV":
        text = data.decode("utf-8-sig")
    else:
        sheet = load_workbook(io.BytesIO(data)).active
        cells = sheet.iter_rows(values_only=True)
        text = "\n".join(",".join(str(c or "") for c in row) for row in cells)
    rows = datasets.run_definition({"dataset": "OWNERS", "columns": COLUMNS}, actor)
    nids = _owner_nids(rows)
    assert nids and all(nid in text for nid in nids)
    assert "•" not in text
