"""The **one** registry of column labels (X8.1's review).

The datasets (``apps/reports/datasets.py``) and the thirteen pre-built reports
(``apps/reports/catalogue.py``) both show columns to the officer, and both print those columns as
the **headings** of an exported file. Before this registry the fixed reports had no labels of
their own, so their exports headed every column with the English column id in **both** languages
— a Bangla PDF whose headings were in English.

So the labels live here, once:

- ``LABELS`` maps a column id to its ``(bn, en)`` label;
- a **dataset** may override a label (the datasets have columns the reports do not, and two
  datasets use the same id for two different things — ``model_name`` is the *approved model* on
  the chassis sheet and the *model* on the model-licence sheet);
- ``label(column_id, override=None)`` is what the exporters call.

A column id that is not in the registry falls back to a readable form of the id in both
languages — so a new column never breaks an export.
"""

from __future__ import annotations

# ------------------------------------------------------------------ the registry

#: The one label per column id: ``id -> (label_bn, label_en)``.
LABELS: dict[str, tuple[str, str]] = {
    # ---- the identity of a thing
    "application_no": ("আবেদন নম্বর", "Application no."),
    # ---- X16: the report of chassis numbers typed by hand
    "motor_no": ("মোটর নম্বর", "Motor no."),
    "manufacturer_text": ("লেখা প্রস্তুতকারক", "Manufacturer (typed)"),
    "decision": ("অনুমোদনকারীর সিদ্ধান্ত", "Approver's decision"),
    "undecided": ("সিদ্ধান্ত বাকি", "Undecided"),
    "added_to_master": ("তালিকায় যোগ হয়েছে", "Added to master"),
    "invoice_no": ("চালান নম্বর", "Invoice no."),
    "invoice_kind": ("চালানের ধরন", "Invoice kind"),
    "registration_no": ("নিবন্ধন নম্বর", "Registration no."),
    "cert_no": ("সার্টিফিকেট নম্বর", "Certificate no."),
    "licence_no": ("লাইসেন্স নম্বর", "Licence no."),
    "chassis_no": ("চেসিস নম্বর", "Chassis no."),
    "case_no": ("মামলা নম্বর", "Case no."),
    "offence_code": ("অপরাধ কোড", "Offence code"),
    "offence": ("অপরাধ", "Offence"),
    "subject_type": ("বিষয়ের ধরন", "Subject type"),
    "booking_no": ("আবেদন নম্বর", "Application no."),
    "driver_no": ("ড্রাইভার নম্বর", "Driver no."),
    "plate_no": ("প্লেট নম্বর", "Plate no."),
    "vehicle_plate": ("যানবাহনের প্লেট", "Vehicle plate"),
    "place_no": ("স্থানের নম্বর", "Place no."),
    "manufacturer_code": ("প্রস্তুতকারকের কোড", "Manufacturer code"),
    # ---- the people
    "applicant_name_bn": ("আবেদনকারী (বাংলা)", "Applicant name (bn)"),
    "applicant_name_en": ("আবেদনকারী (ইংরেজি)", "Applicant name (en)"),
    "holder_name_bn": ("ধারকের নাম (বাংলা)", "Holder name (bn)"),
    "holder_name_en": ("ধারকের নাম (ইংরেজি)", "Holder name (en)"),
    "name_bn": ("নাম (বাংলা)", "Name (bn)"),
    "name_en": ("নাম (ইংরেজি)", "Name (en)"),
    "owner_name": ("মালিকের নাম", "Owner name"),
    "owner_nid": ("মালিকের এনআইডি", "Owner NID"),
    "buyer_nid": ("ক্রেতার এনআইডি", "Buyer NID"),
    "nid": ("এনআইডি", "NID"),
    "payer_name": ("জরিমানা পরিশোধকারী", "Fine payer"),
    "payee": ("প্রাপক", "Payee"),
    # ---- the maker and the model
    "manufacturer": ("প্রস্তুতকারক", "Manufacturer"),
    "manufacturer_name_bn": ("প্রস্তুতকারক (বাংলা)", "Manufacturer (bn)"),
    "manufacturer_name_en": ("প্রস্তুতকারক (ইংরেজি)", "Manufacturer (en)"),
    "model": ("মডেল", "Model"),
    "model_name": ("মডেল", "Model"),
    "model_status": ("মডেলের অবস্থা", "Model status"),
    "approval_status": ("অনুমোদনের অবস্থা", "Approval status"),
    # ---- the licence
    "licence_kind": ("লাইসেন্সের ধরন", "Licence kind"),
    "licence_status": ("লাইসেন্সের অবস্থা", "Licence status"),
    "licence_valid_to": ("লাইসেন্সের মেয়াদ শেষ", "Licence valid to"),
    "quota_total": ("মোট কোটা", "Quota total"),
    "quota_used": ("ব্যবহৃত কোটা", "Quota used"),
    "quota_remaining": ("অবশিষ্ট কোটা", "Quota remaining"),
    # ---- X13.5: the smart plates, the chassis chips and the readers
    "chips_allocated": ("বরাদ্দ চিপ", "Chips allocated"),
    "chips_handed_over": ("হস্তান্তরিত চিপ", "Chips handed over"),
    "chips_installed": ("বসানো চিপ", "Chips installed"),
    "chips_verified": ("যাচাইকৃত চিপ", "Chips verified"),
    "chips_waiting": ("বসানোর অপেক্ষায় চিপ", "Chips waiting to be installed"),
    "registrations": ("চালু নিবন্ধন", "Live registrations"),
    "plates_ordered": ("অর্ডার করা প্লেট", "Plates ordered"),
    "plates_bound": ("বাঁধা প্লেট", "Plates bound"),
    "plates_fitted": ("লাগানো প্লেট", "Plates fitted"),
    "old_plates": ("পুরোনো প্লেট", "Old plates"),
    "old_plates_due": ("সময়সীমা পেরোনো পুরোনো প্লেট", "Old plates past the deadline"),
    "day": ("দিন", "Day"),
    "plate_mismatches": ("প্লেট অমিল", "Plate mismatches"),
    "chip_mismatches": ("চিপ অমিল", "Chip mismatches"),
    "clone_suspected": ("নকলের সন্দেহ", "Clone suspected"),
    "tamper_open": ("টেম্পার লুপ খোলা", "Tamper loop open"),
    "tags_blocked": ("আটকানো ট্যাগ", "Tags blocked"),
    "reader_code": ("রিডারের কোড", "Reader code"),
    "reader_name": ("রিডারের নাম", "Reader name"),
    "reader_kind": ("রিডারের ধরন", "Reader type"),
    "reader_status": ("রিডারের অবস্থা", "Reader status"),
    "last_seen_at": ("শেষ পাঠ", "Last read"),
    "reads": ("পাঠ", "Reads"),
    "proven_reads": ("প্রমাণিত পাঠ", "Proven reads"),
    "watch_events": ("নজরদারির ঘটনা", "Watch events"),
    "watch_open": ("খোলা ঘটনা", "Open events"),
    "watch_cases": ("মামলা খোলা হয়েছে", "Cases opened"),
    "watch_dismissed": ("বাদ দেওয়া ঘটনা", "Dismissed events"),
    # ---- the money
    "amount": ("পরিমাণ", "Amount"),
    "total": ("মোট পরিমাণ", "Total"),
    "paid": ("পরিশোধিত", "Paid"),
    "paid_total": ("পরিশোধিত", "Paid"),
    "unpaid": ("অপরিশোধিত", "Unpaid"),
    "due": ("বকেয়া", "Due"),
    "overdue": ("মেয়াদোত্তীর্ণ বকেয়া", "Overdue"),
    "arrears": ("বকেয়া", "Arrears"),
    "gross": ("মোট আয়", "Gross"),
    "refunded": ("ফেরত", "Refunded"),
    "net": ("নিট আয়", "Net"),
    "fine_amount": ("জরিমানার পরিমাণ", "Fine amount"),
    "fee_code": ("ফির কোড", "Fee code"),
    "transactions": ("লেনদেনের সংখ্যা", "Transactions"),
    "breakdown": ("বিভাজন", "Breakdown"),
    "channel": ("চ্যানেল", "Channel"),
    "kind": ("প্রকার", "Kind"),
    "type": ("প্রকার", "Type"),
    "payer_type": ("পরিশোধকারীর ধরন", "Payer type"),
    "payment_status": ("পরিশোধের অবস্থা", "Payment status"),
    # ---- the place
    "zone": ("অঞ্চল", "Zone"),
    "ward": ("ওয়ার্ড", "Ward"),
    "place": ("স্থান", "Place"),
    "location": ("অবস্থান", "Location"),
    "division": ("ভাগ", "Division"),
    "capacity": ("ধারণক্ষমতা", "Capacity"),
    "occupied": ("ভরাটি", "Occupied"),
    "has_charging": ("চার্জিং আছে", "Has charging"),
    "place_kind": ("স্থানের ধরন", "Place kind"),
    "vehicle_count": ("যানবাহনের সংখ্যা", "Vehicle count"),
    # ---- the state and the clock
    "status": ("অবস্থা", "Status"),
    "state": ("অবস্থা", "State"),
    "registration_status": ("নিবন্ধনের অবস্থা", "Registration status"),
    "module": ("মডিউল", "Module"),
    "breached": ("মেয়াদ অতিক্রান্ত", "Breached"),
    "legally_eligible": ("আইনগতভাবে যোগ্য", "Legally eligible"),
    "registered": ("নিবন্ধিত সংখ্যা", "Registered"),
    "eligible": ("যোগ্য সংখ্যা", "Eligible"),
    "submitted_at": ("জমা করা হয়েছে", "Submitted at"),
    "sla_due_on": ("এসএলএ শেষ", "SLA due on"),
    "issued_on": ("ইস্যু করা হয়েছে", "Issued on"),
    "issued_at": ("ইস্যু করা হয়েছে", "Issued at"),
    "valid_from": ("কার্যকর হয়েছে", "Valid from"),
    "valid_until": ("মেয়াদ শেষ", "Valid until"),
    "filed_at": ("দাখিল করা হয়েছে", "Filed at"),
    "due_date": ("পরিশোধের শেষ তারিখ", "Due date"),
    "renewal_due_on": ("নবায়নের শেষ তারিখ", "Renewal due on"),
    "cycle_no": ("চক্র নম্বর", "Cycle no."),
    "sale_date": ("বিক্রয়ের তারিখ", "Sale date"),
    "accident_date": ("দুর্ঘটনার তারিখ", "Accident date"),
    "scheduled_on": ("নির্ধারিত তারিখ", "Scheduled on"),
    "paid_at": ("পরিশোধিত হয়েছে", "Paid at"),
    "frozen": ("ফ্রিজ", "Frozen"),
    "key": ("কী", "Key"),
    # ---- the totals above a report
    "row_count": ("সারি সংখ্যা", "Rows"),
    "in_review": ("পর্যালোচনাধীন", "In review"),
    "filed": ("দায়েরকৃত", "Filed"),
    "garages": ("গ্যারেজ", "Garages"),
    "charging_points": ("চার্জিং পয়েন্ট", "Charging points"),
}


def label(column_id: str, override: tuple[str, str] | None = None) -> tuple[str, str]:
    """The ``(bn, en)`` label of a column id.

    ``override`` is the dataset's own label, when it has one — a dataset may name a column
    differently (the chassis sheet's ``model_name`` is the *approved model*)."""
    if override is not None:
        return override
    known = LABELS.get(column_id)
    if known is not None:
        return known
    # a column the registry does not know yet: the id in a readable form, in both languages
    readable = column_id.replace("_", " ").capitalize()
    return (readable, readable)
