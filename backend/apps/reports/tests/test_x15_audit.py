# ruff: noqa: F811
"""X1.5 audit fixes in W11.1: owner filters apply to everyone, cases and accidents follow the
same access as their APIs, only open invoices are due, a booking shows its application number
and the CSV opens in Excel with Bangla intact."""

from uuid import uuid4

import pytest

from apps.enforcement.enums import CaseStatus
from apps.enforcement.models import EnfCase
from apps.finance.enums import InvoiceStatus
from apps.finance.models import Invoice
from apps.police.models import PoliceDivision
from apps.reports import datasets
from apps.reports.services import _build_csv
from apps.reports.tests.conftest import fleet  # noqa: F401
from apps.reports.tests.test_builder import (  # noqa: F401  (fixtures and helpers)
    actor,
    division,
    offence_type,
    police_officer,
    seeds,
)
from apps.workflow.tests.test_engine import masters, person, world  # noqa: F401

pytestmark = pytest.mark.django_db


@pytest.fixture
def other_division(db):
    return PoliceDivision.objects.get(code="LALBAGH")


def run(user, dataset, columns, **kwargs):
    return datasets.run_definition({"dataset": dataset, "columns": columns, **kwargs}, user)


def test_the_owner_filters_apply_to_an_all_scope_user_too(fleet, person):
    admin = person("dscc_admin", scope="ALL")
    everyone = run(admin, "OWNERS", ["name_en", "vehicle_count", "zone"])
    in_a = run(
        admin,
        "OWNERS",
        ["name_en", "vehicle_count", "zone"],
        filters={"op_zone": str(fleet.a.pk)},
    )
    assert {r["zone"] for r in in_a} == {fleet.a.code}
    assert all(r["vehicle_count"] > 0 for r in in_a)
    assert len(in_a) < len(everyone)


def test_only_open_invoices_are_due(fleet, person):
    admin = person("dscc_admin", scope="ALL")
    Invoice.objects.filter(pk=fleet.owed.pk).update(status=InvoiceStatus.REFUNDED, paid_total=1)
    rows = run(admin, "INVOICES_DUES", ["invoice_no", "due", "overdue", "status"])
    row = next(r for r in rows if r["invoice_no"] == fleet.owed.invoice_no)
    assert (row["due"], row["overdue"]) == ("0.00", "0.00")


def case_in(division, offence_type, officer, number):
    return EnfCase.objects.create(
        case_no=number,
        offence_type=offence_type,
        subject_type="VEHICLE",
        subject_id=uuid4(),
        police_division=division,
        status=CaseStatus.FILED,
        fine_amount=1000,
        filed_by=officer,
    )


def test_cases_are_those_of_the_case_list_and_stay_in_the_division(
    police_officer, division, other_division, offence_type
):
    case_in(division, offence_type, police_officer, "CASE-X15-1")
    case_in(other_division, offence_type, police_officer, "CASE-X15-2")
    rows = run(police_officer, "CASES", ["case_no"])
    assert [r["case_no"] for r in rows] == ["CASE-X15-1"]


@pytest.mark.parametrize("role", ["police_countersigner", "auditor"])
def test_a_page_permission_alone_opens_no_case_or_accident_report(person, role):
    user = person(role, scope="ALL")
    assert not datasets.can_access_dataset(user, "CASES")
    assert not datasets.can_access_dataset(user, "ACCIDENTS")
    assert datasets.can_access_dataset(person("case_officer", scope="ALL"), "CASES")


def test_the_csv_starts_with_a_bom_so_excel_reads_bangla():
    data = _build_csv(("name_bn",), [{"name_bn": "রহিম"}])
    assert data.startswith(b"\xef\xbb\xbf") and "রহিম" in data.decode("utf-8-sig")


def test_the_booking_column_is_the_application_number():
    labels = {cid: en for cid, _bn, en in datasets.column_labels("BOOKINGS")}
    assert labels["booking_no"] == "Application no."
