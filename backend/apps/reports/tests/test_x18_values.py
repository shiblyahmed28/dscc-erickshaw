"""B-042: a report prints words for its status, kind and type codes, not the codes."""

from apps.compliance.enums import CertStatus, CycleStatus
from apps.enforcement.enums import AccidentStatus, CaseStatus, SubjectType
from apps.finance.enums import InvoiceKind, InvoiceStatus, PaymentStatus, RefundStatus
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
