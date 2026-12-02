"""Seed the fee types (docs/BUSINESS_RULES.md §3). Idempotent; existing rows are left alone."""

from datetime import date
from decimal import Decimal
from typing import Any

from django.core.management.base import BaseCommand

from apps.core import audit
from apps.core.enums import AuditAction
from apps.finance.enums import CAPACITY_OF, LICENCE_FEES_NO_VAT, RETIRED_FEES, FeeCode
from apps.finance.models import FeeType, TaxSetting

SCHEDULE_II = "S.R.O. 384-Law/2026, Schedule II"
DSCC_NOTICE = "DSCC notice, 3 Nov 2026"
DSCC_REVISION_R = "DSCC decision (Revision R)"
FROM_GAZETTE = date(2026, 10, 29)
FROM_DSCC_NOTICE = date(2026, 11, 3)
REVISION_X = "DSCC decision (Revision X §5)"
RETIRED_BN = "বাতিল ফি: পুরনো ইনভয়েস দেখার জন্য রাখা হয়েছে (W8.1-এর মালিকের তথ্য পরিবর্তন ফি এর জায়গায়)।"
RETIRED_EN = (
    "Retired fee: kept so old invoices stay readable (replaced by the W8.1 owner data change fee)."
)
PENDING_BN = "ডিএসসিসির সিদ্ধান্তের অপেক্ষায়: নির্ধারণ না হওয়া পর্যন্ত আদায় করা যাবে না।"
PENDING_EN = "Pending DSCC decision: cannot be billed until the amount is set."

# code -> (name_bn, name_en, amount, reference, effective_from, active)
FEES: dict[str, tuple[str, str, str, str, date, bool]] = {
    FeeCode.FORM: (
        "আবেদন ফরম ফি",
        "Application form fee",
        "100",
        DSCC_NOTICE,
        FROM_DSCC_NOTICE,
        True,
    ),
    FeeCode.REG_2P: (
        "নিবন্ধন ফি (দুই যাত্রী)",
        "Registration fee (2 passengers)",
        "8000",
        SCHEDULE_II,
        FROM_GAZETTE,
        True,
    ),
    FeeCode.REG_4P: (
        "নিবন্ধন ফি (চার যাত্রী)",
        "Registration fee (4 passengers)",
        "10000",
        SCHEDULE_II,
        FROM_GAZETTE,
        True,
    ),
    FeeCode.RENEW_2P: (
        "নবায়ন ফি (দুই যাত্রী)",
        "Renewal fee (2 passengers)",
        "4000",
        SCHEDULE_II,
        FROM_GAZETTE,
        True,
    ),
    FeeCode.RENEW_4P: (
        "নবায়ন ফি (চার যাত্রী)",
        "Renewal fee (4 passengers)",
        "5000",
        SCHEDULE_II,
        FROM_GAZETTE,
        True,
    ),
    FeeCode.FITNESS: (
        "ফিটনেস পরিদর্শন ফি",
        "Fitness inspection fee",
        "1000",
        SCHEDULE_II,
        FROM_GAZETTE,
        True,
    ),
    FeeCode.DUP_PLATE: (
        "ডুপ্লিকেট নম্বর প্লেট ফি",
        "Duplicate plate fee",
        "0",
        "",
        FROM_GAZETTE,
        False,
    ),
    FeeCode.DUP_BLUE_BOOK: (
        "ডুপ্লিকেট ব্লু-বুক ফি",
        "Duplicate Blue Book fee",
        "0",
        "",
        FROM_GAZETTE,
        False,
    ),
    FeeCode.TRANSFER: (
        "মালিকানা হস্তান্তর ফি",
        "Ownership transfer fee",
        "500",
        DSCC_REVISION_R,
        FROM_GAZETTE,
        True,
    ),
    FeeCode.LATE_RENEWAL: ("বিলম্বে নবায়ন ফি", "Late renewal fee", "0", "", FROM_GAZETTE, False),
    # R4.1: new fees, all amounts editable in master settings; VAT is added on top
    FeeCode.PLATE_PRINT: (
        "নম্বর প্লেট ছাপার ফি",
        "Number plate print fee",
        "100",
        DSCC_REVISION_R,
        FROM_GAZETTE,
        True,
    ),
    FeeCode.CARD_PRINT: (
        "নিবন্ধন কার্ড ছাপার ফি",
        "Registration card print fee",
        "100",
        DSCC_REVISION_R,
        FROM_GAZETTE,
        True,
    ),
    FeeCode.OWNER_INFO_CHANGE: (
        "মালিকের তথ্য পরিবর্তন ফি",
        "Owner information change fee",
        "1000",
        DSCC_REVISION_R,
        FROM_GAZETTE,
        False,  # retired in X1.4 (replaced by OWNER_CHANGE)
    ),
    # W8.1: services after registration — default 500 + VAT each, DSCC settings.
    FeeCode.OWNER_CHANGE: (
        "মালিকের তথ্য পরিবর্তন ফি",
        "Owner data change fee",
        "500",
        DSCC_REVISION_R,
        FROM_GAZETTE,
        True,
    ),
    FeeCode.VEHICLE_CHANGE: (
        "যানবাহনের তথ্য পরিবর্তন ফি",
        "Vehicle data change fee",
        "500",
        DSCC_REVISION_R,
        FROM_GAZETTE,
        True,
    ),
    FeeCode.DRIVER_CHANGE: (
        "চালক পরিবর্তন ফি",
        "Driver change fee",
        "500",
        DSCC_REVISION_R,
        FROM_GAZETTE,
        True,
    ),
    # W10.1: enforcement fine — payee GOB_TREASURY, amount from Police settings
    FeeCode.FINE: (
        "আইন প্রয়োগ জরিমানা",
        "Enforcement fine",
        "0",
        "Police settings (per offence)",
        FROM_GAZETTE,
        True,
    ),
    # X3.2: the licensing modules (REVISION_X §5); amounts are DSCC master settings
    **{
        code: (bn, en, amount, REVISION_X, FROM_GAZETTE, True)
        for code, bn, en, amount in (
            (
                FeeCode.MFR_APP,
                "প্রস্তুতকারক লাইসেন্সের আবেদন ফি",
                "Manufacturer licence application fee",
                "5000",
            ),
            (FeeCode.MFR_LIC, "প্রস্তুতকারক লাইসেন্স ফি", "Manufacturer licence fee", "50000"),
            (
                FeeCode.MFR_RENEW,
                "প্রস্তুতকারক লাইসেন্স নবায়ন ফি",
                "Manufacturer licence renewal fee",
                "25000",
            ),
            (FeeCode.MODEL_APP, "মডেল অনুমোদন ফি", "Model approval fee", "5000"),
            (FeeCode.DL_LEARNER, "শিক্ষানবিশ অনুমতিপত্র ফি", "Learner permit fee", "100"),
            (FeeCode.DL_LIC, "ড্রাইভিং লাইসেন্স ফি", "Driving licence fee", "2000"),
            (FeeCode.DL_RENEW, "ড্রাইভিং লাইসেন্স নবায়ন ফি", "Driving licence renewal fee", "1000"),
            (
                FeeCode.GAR_APP,
                "গ্যারেজ/চার্জিং লাইসেন্সের আবেদন ফি",
                "Garage/charging licence application fee",
                "500",
            ),
            (FeeCode.GAR_LIC, "গ্যারেজ লাইসেন্স ফি", "Garage licence fee", "10000"),
            (FeeCode.GAR_RENEW, "গ্যারেজ লাইসেন্স নবায়ন ফি", "Garage licence renewal fee", "5000"),
            (FeeCode.CHG_LIC, "চার্জিং পয়েন্ট লাইসেন্স ফি", "Charging point licence fee", "10000"),
            (
                FeeCode.CHG_RENEW,
                "চার্জিং পয়েন্ট লাইসেন্স নবায়ন ফি",
                "Charging point licence renewal fee",
                "5000",
            ),
        )
    },
}


def _adopt_default(code: str) -> bool:
    """A fee seeded as "pending" gets the default DSCC has since decided, but only while nobody
    has touched the row: amount 0, inactive, the pending note, never saved by a person."""
    _bn, _en, amount, ref, start, active = FEES[code]
    rows = FeeType.objects.filter(
        code=code,
        effective_from=start,
        amount=0,
        is_active=False,
        note_bn=PENDING_BN,
        updated_by__isnull=True,
    )
    adopted = False
    for row in rows:  # saved one by one: the price change is audited and the fee cache told
        adopted = True
        row.amount, row.is_active, row.gazette_ref = Decimal(amount), active, ref
        row.note_bn = row.note_en = ""
        row.save()
        audit.record(
            actor=None,
            action=AuditAction.UPDATE,
            entity="finance.fee_type",
            entity_id=row.pk,
            before={"code": code, "amount": "0.00", "is_active": False},
            after={"code": code, "amount": str(row.amount), "is_active": active},
        )
    return adopted


def _note(code: str, active: bool, lang: str) -> str:
    if code in RETIRED_FEES:
        return RETIRED_BN if lang == "bn" else RETIRED_EN
    if active:
        return ""
    return PENDING_BN if lang == "bn" else PENDING_EN


class Command(BaseCommand):
    help = (
        "Seed the fee types (Schedule II, FORM from 2026-11-03, 4 pending fees inactive, "
        "3 R4.1 fees, 3 W8.1 service fees, FINE, 12 X3.2 licence fees) and the tax setting."
    )

    def handle(self, *args: Any, **options: Any) -> None:
        from apps.finance import channels, payees

        for code in payees.DEFAULTS:  # the payees and the payment-page buttons (W3.1)
            payees.get(code)
        channels.ensure_master()
        created = 0
        for code, (name_bn, name_en, amount, ref, start, active) in FEES.items():
            _, was_created = FeeType.objects.get_or_create(
                code=code,
                effective_from=start,
                defaults={
                    "name_bn": name_bn,
                    "name_en": name_en,
                    "amount": Decimal(amount),
                    "passenger_capacity": CAPACITY_OF.get(code),
                    # the form fee is a service charge (W3.1); a fine carries no VAT or Tax
                    # unless DSCC switches it on in the FINE fee row (X1.3); the FINE amount is
                    # not used: each offence has its own (Police settings)
                    # X3.2: the licence application fees carry no VAT by default (§5)
                    "vat_applicable": code not in (FeeCode.FORM, FeeCode.FINE)
                    and code not in LICENCE_FEES_NO_VAT,
                    "tax_applicable": code != FeeCode.FINE,
                    "gazette_ref": ref,
                    "is_active": active,
                    "note_bn": _note(code, active, "bn"),
                    "note_en": _note(code, active, "en"),
                },
            )
            created += was_created
        self.stdout.write(f"seed_fees: {created} created")
        if _adopt_default(FeeCode.TRANSFER):
            self.stdout.write("seed_fees: the pending TRANSFER fee got its default amount (W8.1)")
        # the tax setting (VAT 15 %, Tax 0) is part of the fee configuration (R4.1)
        if not TaxSetting.objects.exists():
            TaxSetting.objects.create(
                vat_rate=Decimal("15.00"),
                tax_value=Decimal("0"),
                gazette_ref="DSCC decision (Revision R, R-D34v)",
                effective_from=FROM_GAZETTE,
            )
            self.stdout.write("seed_fees: tax setting created (VAT 15 %, Tax 0)")
