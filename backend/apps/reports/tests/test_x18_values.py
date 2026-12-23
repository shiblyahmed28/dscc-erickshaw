"""B-042: a report prints words for its status, kind and type codes, not the codes."""

import pytest

from apps.compliance.enums import CertStatus, CycleStatus
from apps.enforcement.enums import AccidentStatus, CaseStatus, SubjectType
from apps.finance.enums import InvoiceKind, InvoiceStatus, PaymentStatus, RefundStatus
from apps.finance.models import FeeType
from apps.fleet.enums import ChassisStatus, ModelStatus, RegistrationStatus
from apps.geo.enums import GarageStatus
from apps.licensing.enums import LicenceKind, LicenceStatus
from apps.reports import values
from apps.workflow.enums import ApplicationType, ChassisDecision


def test_every_code_of_the_report_enums_has_words():
    enums = (
        AccidentStatus, ApplicationType, CaseStatus, CertStatus, ChassisDecision,
        ChassisStatus, CycleStatus, GarageStatus, InvoiceKind, InvoiceStatus, LicenceKind,
        LicenceStatus, ModelStatus, PaymentStatus, RefundStatus, RegistrationStatus,
        SubjectType,
    )  # fmt: skip
    missing = [f"{e.__name__}.{v}" for e in enums for v in e.values if values.words(v) is None]

    assert missing == []


def test_export_rows_get_words_in_code_columns_only():
    rows = [{"status": "ACTIVE", "name_en": "ACTIVE", "state": "AWAITING_ISSUE", "type": "X_1"}]

    out = values.localise(rows)[0]

    assert out["status"] == "সক্রিয়"
    assert out["name_en"] == "ACTIVE"
    assert out["state"] != "AWAITING_ISSUE"
    assert out["type"] == "X_1"
    assert rows[0]["status"] == "ACTIVE"
    assert values.value_labels(rows)["ACTIVE"] == ["সক্রিয়", "Active"]


@pytest.mark.django_db
def test_money_columns_name_the_payee_the_fee_and_the_channel():
    """B-054: GOB_TREASURY, CHG_LIC and DBBL_NEXUS were printed as they are."""
    fee = FeeType.objects.filter(code="CHG_LIC").order_by("effective_from").last()
    assert fee is not None
    rows = [{"payee": "GOB_TREASURY", "channel": "DBBL_NEXUS", "fee_code": "CHG_LIC"}]

    labels = values.value_labels(rows)

    assert set(labels) == {"GOB_TREASURY", "DBBL_NEXUS", "CHG_LIC"}
    assert values.localise(rows)[0]["fee_code"] == fee.name_bn
