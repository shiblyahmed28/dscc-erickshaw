# ruff: noqa: F811
"""Security fixes from docs/reports/check-W8.1-W11.1.md: report export files, spreadsheet cells
and the dues a Police user sees (ADR-W-018). Lives here for the issued-registration fixtures."""

import io
from uuid import uuid4

import pytest
from openpyxl import load_workbook

from apps.compliance import hooks
from apps.core.enums import FilePurpose
from apps.core.files import can_access
from apps.core.models import File
from apps.finance import invoices, selectors
from apps.finance.enums import InvoiceKind
from apps.reports.services import _build_csv, _build_xlsx
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401
from apps.workflow.tests.test_w82 import fees, issued  # noqa: F401

pytestmark = pytest.mark.django_db


def test_the_generic_file_route_never_serves_a_report_export(person):
    requester, auditor = person("dscc_admin"), person("super_admin")
    export = File.objects.create(
        bucket="b",
        object_key="exports/x.csv",
        original_name="x.csv",
        mime_type="text/csv",
        size_bytes=1,
        sha256="0" * 64,
        purpose=FilePurpose.REPORT_EXPORT,
        uploaded_by=requester,
    )
    assert not can_access(requester, export)  # only the reports endpoint checks the expiry
    assert not can_access(auditor, export)


@pytest.mark.parametrize("typed", ["=1+1", "+cmd", "-2", "@SUM(A1)", "\t=1", "\r=1"])
def test_typed_text_never_becomes_a_spreadsheet_formula(typed):
    rows = [{"name": typed, "ward": uuid4()}]
    sheet = load_workbook(io.BytesIO(_build_xlsx(("name", "ward"), rows))).active
    assert sheet["A2"].data_type == "s" and sheet["A2"].value.startswith("'")
    assert sheet["B2"].value == str(rows[0]["ward"])
    assert _build_csv(("name",), rows).decode().splitlines()[1].lstrip('"').startswith("'")


def test_police_see_only_treasury_money_in_profile_dues(issued, person):
    reg = issued["reg"]
    staff = issued["world"].actor
    for code, kind in (("RENEW_4P", InvoiceKind.RENEWAL), ("FITNESS", InvoiceKind.FITNESS)):
        invoices.create_invoice(
            actor=staff,
            kind=kind,
            lines=[(code, 1)],
            payer_person=reg.owner_person,
            registration=reg,
            note="test",
        )
    dscc, police = person("dscc_admin"), person("police_admin")
    mine = hooks.vehicle_dues(reg.vehicle, dscc)["dues"]
    theirs = hooks.vehicle_dues(reg.vehicle, police)["dues"]
    assert len(theirs["invoices"]) < len(mine["invoices"])
    assert [i["kind"] for i in theirs["invoices"]] == [InvoiceKind.FITNESS]
    assert float(theirs["arrears"]) == float(theirs["invoices"][0]["balance"])
    all_open = selectors.person_dues(reg.owner_person, dscc)["open_invoices"]
    treasury = selectors.person_dues(reg.owner_person, police)["open_invoices"]
    assert treasury < all_open
