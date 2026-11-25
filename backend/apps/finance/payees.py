"""Who a fee is paid to (W3.1, ADR-W-018): the payee of a fee type, of an invoice, and who may
record a counter or pay-order payment for it."""

from collections.abc import Iterable
from typing import Any

from apps.core.exceptions import BusinessRuleError
from apps.core.messages import message_pair
from apps.iam import selectors as iam_selectors
from apps.iam.models import organisation_of_kind

from .enums import TREASURY_FEES, PayeeCode
from .models import FeeType, Invoice, Payee

RECORD_DSCC = "payment.record_dscc"
RECORD_POLICE = "payment.record_police"


# the two payees the migration creates; made again here when a database lost them (a test flush)
DEFAULTS: dict[str, tuple[str, str, str]] = {
    "DSCC": ("ঢাকা দক্ষিণ সিটি কর্পোরেশন", "Dhaka South City Corporation", "DSCC"),
    "GOB_TREASURY": (
        "গণপ্রজাতন্ত্রী বাংলাদেশ সরকারের কোষাগার",
        "Government of Bangladesh treasury",
        "TREASURY",
    ),
}


def get(code: str) -> Payee:
    if code not in DEFAULTS:
        raise BusinessRuleError.from_code("PAYEE_NOT_FOUND")
    bn, en, org_kind = DEFAULTS[code]
    payee, _ = Payee.objects.get_or_create(code=code, defaults={"name_bn": bn, "name_en": en})
    if payee.organisation_id is None:  # a database that lost it, or an older row
        payee.organisation = organisation_of_kind(org_kind)
        payee.save(update_fields=["organisation", "updated_at"])
    return payee


def default_for_fee(fee_code: str) -> Payee:
    """The payee of a fee type that was created without one: the treasury for the fitness fee,
    DSCC for everything else (the fee rows themselves carry the real answer afterwards)."""
    return get(PayeeCode.GOB_TREASURY if fee_code in TREASURY_FEES else PayeeCode.DSCC)


def of_fee_types(fee_types: Iterable[FeeType]) -> Payee:
    """The one payee of an invoice's lines; lines of two payees cannot share an invoice."""
    payees = {ft.payee_id: ft.payee for ft in fee_types}
    if not payees:
        raise BusinessRuleError.from_code("INVOICE_EMPTY")
    if len(payees) > 1:
        raise BusinessRuleError.from_code("INVOICE_MIXED_PAYEES")
    return next(iter(payees.values()))


def record_permission(payee: Payee) -> str:
    """The permission an operator needs to record a counter or pay-order payment for this payee:
    DSCC's own fees by DSCC operators, the treasury's fees by police operators."""
    return RECORD_DSCC if payee.code == PayeeCode.DSCC else RECORD_POLICE


def may_record(actor: Any, payee: Payee) -> bool:
    return bool(
        iam_selectors.is_super_admin(actor)
        or iam_selectors.effective_access(actor).has(record_permission(payee))
    )


def assert_may_record(actor: Any, invoice: Invoice) -> None:
    """Refuse (403) a counter or pay-order recording by someone who does not work for the payee."""
    if not may_record(actor, invoice.payee):
        bn, en = message_pair("PAYEE_OPERATOR_REQUIRED")
        raise BusinessRuleError("PAYEE_OPERATOR_REQUIRED", bn, en, status=403)
