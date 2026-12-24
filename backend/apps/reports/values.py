"""The words of the codes a report row can hold (B-042): status, kind and type columns.

One list for the exported files and the screen, so neither prints ``ACTIVE`` or
``AWAITING_ISSUE``. A code that is not listed stays as it is; a test keeps the list complete."""

from __future__ import annotations

from typing import Any

from apps.finance.models import FeeType
from apps.finance.receipts import CHANNEL_LABELS
from apps.workflow.enums import STATE_INFO

#: The columns whose values are codes. Names, numbers and typed text are never touched.
CODE_COLUMNS = frozenset(
    {
        "approval_status", "breakdown", "channel", "decision", "fee_code", "invoice_kind", "key",
        "licence_kind", "licence_status", "model_status",
        "module", "payee", "payer_type", "payment_status",
        "place_kind", "reader_kind", "reader_status", "row_kind", "state", "status",
        "subject_type", "type",
    }
)  # fmt: skip

_WORDS: dict[str, tuple[str, str]] = {
    "ACTIVE": ("সক্রিয়", "Active"),
    "ADD_TO_MASTER": ("তালিকায় যোগ", "Add to master"),
    "AMOUNT": ("পরিমাণ", "Amount"),
    "APPLICATION": ("আবেদন", "Application"),
    "APPROVED": ("অনুমোদিত", "Approved"),
    "AVAILABLE": ("খালি", "Available"),
    "BLOCKED": ("বন্ধ করা", "Blocked"),
    "BOUND": ("যুক্ত", "Bound"),
    "CANCEL": ("বাতিলকরণ", "Cancellation"),
    "CANCELLED": ("বাতিল", "Cancelled"),
    "CHARGING": ("চার্জিং পয়েন্ট", "Charging point"),
    "CLOSED": ("বন্ধ", "Closed"),
    "COMPLIANT": ("হালনাগাদ", "Compliant"),
    "DENIED": ("নামঞ্জুর", "Denied"),
    "DISABLED": ("নিষ্ক্রিয়", "Disabled"),
    "DISMISSED": ("খারিজ", "Dismissed"),
    "DRAFT": ("খসড়া", "Draft"),
    "DRIVER": ("চালক", "Driver"),
    "DRIVER_CARD": ("চালক পরিচয়পত্র", "Driver card"),
    "DRIVER_CHANGE": ("চালক পরিবর্তন", "Driver change"),
    "DRIVING": ("ড্রাইভিং", "Driving"),
    "DRIVING_LICENCE": ("ড্রাইভিং লাইসেন্স", "Driving licence"),
    "DL_EXAM": ("ড্রাইভিং পরীক্ষা", "Driving licence exam"),
    "SITE_VISIT": ("স্থান পরিদর্শন", "Site visit"),
    "FACTORY_VISIT": ("কারখানা পরিদর্শন", "Factory visit"),
    "DUPLICATE_BLUE_BOOK": ("ব্লু-বুকের প্রতিলিপি", "Duplicate Blue Book"),
    "DUPLICATE_PLATE": ("প্লেটের প্রতিলিপি", "Duplicate plate"),
    "END_OF_LIFE": ("আয়ু শেষ", "End of life"),
    "EXPIRED": ("মেয়াদোত্তীর্ণ", "Expired"),
    "FAILED": ("ব্যর্থ", "Failed"),
    "FILED": ("দায়ের করা", "Filed"),
    "FINE": ("জরিমানা", "Fine"),
    "GOB_TREASURY": ("সরকারি কোষাগার", "Government treasury"),
    "FITNESS": ("ফিটনেস", "Fitness"),
    "FITNESS_RENEWAL": ("ফিটনেস নবায়ন", "Fitness renewal"),
    "FIXED": ("স্থির", "Fixed"),
    "FORWARDED": ("আদালতে পাঠানো", "Forwarded to court"),
    "FORWARDED_TO_COURT": ("আদালতে পাঠানো", "Forwarded to court"),
    "GARAGE": ("গ্যারেজ", "Garage"),
    "GARAGE_LICENCE": ("গ্যারেজ লাইসেন্স", "Garage licence"),
    "HANDHELD": ("হাতে ধরা", "Handheld"),
    "INITIATED": ("শুরু হয়েছে", "Initiated"),
    "KEEP_MANUAL": ("হাতে লেখা রাখা", "Keep as typed"),
    "LEARNER": ("শিক্ষানবিশ", "Learner"),
    "LICENCE_RENEWAL": ("লাইসেন্স নবায়ন", "Licence renewal"),
    "MANUAL": ("হাতে তৈরি", "Manual"),
    "MANUFACTURER": ("প্রস্তুতকারক", "Manufacturer"),
    "MANUFACTURER_LICENCE": ("প্রস্তুতকারক লাইসেন্স", "Manufacturer licence"),
    "MODEL": ("মডেল", "Model"),
    "MODEL_APPROVAL": ("মডেল অনুমোদন", "Model approval"),
    "NEW": ("নতুন", "New"),
    "OPEN": ("খোলা", "Open"),
    "OVERDUE": ("সময় পেরিয়েছে", "Overdue"),
    "OWNER": ("মালিক", "Owner"),
    "OWNER_CHANGE": ("মালিকের তথ্য পরিবর্তন", "Owner change"),
    "PAID": ("পরিশোধিত", "Paid"),
    "PAID_OUT": ("ফেরত দেওয়া হয়েছে", "Paid out"),
    "PARTIAL": ("আংশিক", "Partly paid"),
    "PAYMENT": ("পরিশোধ", "Payment"),
    "PENDING": ("অপেক্ষমাণ", "Pending"),
    "PENDING_COUNTERSIGN": ("প্রতিস্বাক্ষরের অপেক্ষায়", "Waiting for countersignature"),
    "REFUND": ("ফেরত", "Refund"),
    "REFUNDED": ("ফেরত দেওয়া", "Refunded"),
    "REGISTERED": ("নিবন্ধিত", "Registered"),
    "REGULARISE": ("নিয়মিতকরণ", "Regularisation"),
    "REJECTED": ("প্রত্যাখ্যাত", "Rejected"),
    "RENEWAL": ("নবায়ন", "Renewal"),
    "REPORTED": ("জানানো হয়েছে", "Reported"),
    "REQUEST": ("সেবার অনুরোধ", "Service request"),
    "REQUESTED": ("অনুরোধ করা", "Requested"),
    "RESERVED": ("সংরক্ষিত", "Reserved"),
    "REVERSED": ("ফেরানো", "Reversed"),
    "REVOKED": ("প্রত্যাহার", "Revoked"),
    "SETTLED": ("নিষ্পত্তি", "Settled"),
    "SUCCESS": ("সফল", "Successful"),
    "SUSPENDED": ("স্থগিত", "Suspended"),
    "TRANSFER": ("মালিকানা হস্তান্তর", "Transfer"),
    "UNDER_INVESTIGATION": ("তদন্তাধীন", "Under investigation"),
    "UNPAID": ("অপরিশোধিত", "Unpaid"),
    "UPCOMING": ("আসন্ন", "Upcoming"),
    "USED": ("ব্যবহৃত", "Used"),
    "VALID": ("বৈধ", "Valid"),
    "VEHICLE": ("যানবাহন", "Vehicle"),
    "VEHICLE_CHANGE": ("যানবাহন পরিবর্তন", "Vehicle change"),
    "WAIVED": ("মওকুফ", "Waived"),
    "WITHDRAWN": ("প্রত্যাহৃত", "Withdrawn"),
    # the module column
    "registration": ("নিবন্ধন", "Registration"),
    "police_fitness": ("পুলিশ ফিটনেস", "Police fitness"),
    "enforcement": ("ট্রাফিক আইন প্রয়োগ", "Traffic enforcement"),
    "manufacturer": ("প্রস্তুতকারক", "Manufacturer"),
    "driving": ("ড্রাইভিং লাইসেন্স", "Driving licence"),
    "garage": ("গ্যারেজ ও চার্জিং", "Garage and charging"),
    "licensing": ("লাইসেন্সিং", "Licensing"),
    "finance": ("অর্থ", "Finance"),
    # the breakdown column of the revenue summary
    "channel": ("মাধ্যম", "Channel"),
    "fee": ("ফি", "Fee"),
    "payee": ("প্রাপক", "Payee"),
    "zone": ("অঞ্চল", "Zone"),
}


def words(code: str) -> tuple[str, str] | None:
    """``(bn, en)`` for a code, or None when the value is not a known code."""
    if code in _WORDS:
        return _WORDS[code]
    if code in STATE_INFO:
        bn, en, *_ = STATE_INFO[code]
        return bn, en
    return CHANNEL_LABELS.get(code)


def word(code: str, lang: str, fallback: str = "") -> str:
    """The code in words for a sentence (the assistant); ``fallback`` when it is not listed."""
    found = words(code)
    if found is None:
        return fallback or code
    return found[0] if lang == "bn" else found[1]


def fee_words(codes: set[str]) -> dict[str, tuple[str, str]]:
    """Fee codes are named by the fee table, newest version last (B-054)."""
    if not codes:
        return {}
    found = FeeType.objects.filter(code__in=codes).order_by("effective_from")
    return {f.code: (f.name_bn, f.name_en) for f in found}


def _labels(rows: list[dict[str, Any]]) -> dict[str, tuple[str, str]]:
    codes = {
        str(value)
        for row in rows
        for column, value in row.items()
        if column in CODE_COLUMNS and value
    }
    known = {code: label for code in codes if (label := words(code))}
    return known | fee_words(codes - set(known))


def value_labels(rows: list[dict[str, Any]]) -> dict[str, list[str]]:
    """``{code: [bn, en]}`` for the codes these rows hold, for the screen."""
    return {code: list(label) for code, label in _labels(rows).items()}


def localise(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The rows of an exported file: Bangla words in the code columns, as the headings are."""
    labels = _labels(rows)
    out = []
    for row in rows:
        new = dict(row)
        for column in CODE_COLUMNS & new.keys():
            if label := labels.get(str(new[column])):
                new[column] = label[0]
        out.append(new)
    return out
