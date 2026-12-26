"""The problems of an uploaded list in Bangla (X18 B-108).

The import checks write their notes in English, one short sentence per column. The screen shows
them to people who work in Bangla, so each note gets its Bangla words here; the column's own name
stays in brackets, because that is what the person looks for in the file."""

import re
from collections.abc import Callable
from typing import Any

from .i18n import bn_digits

COLUMNS_BN = {
    "manufacturer": "প্রস্তুতকারক",
    "chassis_no": "চেসিস নম্বর",
    "motor_no": "মোটর নম্বর",
    "model": "মডেল",
    "year": "সাল",
    "seat_capacity": "আসন",
    "controller_no": "কন্ট্রোলার নম্বর",
    "speed_limiter_kmh": "গতি সীমাবদ্ধকের রেটিং",
    "horn_db": "হর্নের রেটিং",
    "speedometer_fitted": "স্পিডোমিটার লাগানো আছে কি না",
    "speedometer_serial": "স্পিডোমিটার নম্বর",
    "length_mm": "দৈর্ঘ্য",
    "width_mm": "প্রস্থ",
    "height_mm": "উচ্চতা",
    "battery_type": "ব্যাটারির ধরন",
    "battery_capacity_ah": "ব্যাটারির ক্ষমতা",
    "battery_voltage_v": "ব্যাটারির ভোল্টেজ",
    "battery_weight_kg": "ব্যাটারির ওজন",
    "battery_purchase_date": "ব্যাটারি কেনার তারিখ",
    "battery_serial": "ব্যাটারির সিরিয়াল",
    "battery_count": "ব্যাটারির সংখ্যা",
}


class Note(str):
    """An English note that brings its own Bangla words (a business rule's message)."""

    bn: str

    def __new__(cls, en: str, bn: str) -> Note:
        note = super().__new__(cls, en)
        note.bn = bn
        return note


def _column(name: str) -> str:
    label = COLUMNS_BN.get(name)
    return f"{label} ({name})" if label else name


_Words = str | Callable[[re.Match[str]], str]
# what follows "column: "
_AFTER: list[tuple[str, _Words]] = [
    (r"required", "দিতে হবে"),
    (r"too long", "বেশি লম্বা"),
    (r"already recorded", "আগেই তালিকায় আছে"),
    (r"repeated in the file \(row (\d+)\)", lambda m: f"ফাইলে দুবার আছে (সারি {bn_digits(m[1])})"),
    (r"not a number", "সংখ্যা নয়"),
    (r"must not be negative", "শূন্যের কম হতে পারে না"),
    (r"use YYYY-MM-DD", "YYYY-MM-DD আকারে লিখুন"),
    (r"not a valid year", "সালটি ঠিক নয়"),
    (r"use 2 or 4", "২ বা ৪ লিখুন"),  # noqa: RUF001
    (r"use LEAD_ACID, (.+)", lambda m: f"এর একটি লিখুন: LEAD_ACID, {m[1].replace(' or ', ', ')}"),
    (r"use a whole number from 1", "১ বা তার বেশি পূর্ণ সংখ্যা লিখুন"),
    (r"use a whole number", "পূর্ণ সংখ্যা লিখুন"),
    (r"use yes or no", "yes বা no লিখুন"),
    (r"required \(the seats and the quota come from the model\)",
     "দিতে হবে (আসন ও কোটা মডেল থেকে আসে)"),
    (r"give a code or a name", "কোড বা নাম দিন"),
    (r"unknown \((.+)\)", lambda m: f"তালিকায় নেই ({m[1]})"),
]  # fmt: skip
# whole notes
_WHOLE: list[tuple[str, _Words]] = [
    (r"manufacturer (.+): a name is needed to add a new one",
     lambda m: f"প্রস্তুতকারক {m[1]}: নতুন যোগ করতে নাম লাগবে"),
    (r"model (.+): no valid model licence", lambda m: f"মডেল {m[1]}: চালু মডেল লাইসেন্স নেই"),
    (r"model (.+): over the quota \((-?\d+) places left\)",
     lambda m: f"মডেল {m[1]}: কোটা ছাড়িয়ে গেছে (বাকি {bn_digits(m[2])}টি)"),
    (r"picture (.+): not a JPEG or PNG picture",
     lambda m: f"ছবি {m[1]}: JPEG বা PNG ছবি নয়"),
    (r"chassis plate photo: required \((.+) in the ZIP\)",
     lambda m: f"চেসিস প্লেটের ছবি লাগবে (ZIP-এ {m[1]})"),
    (r"ward_no must be a ward number from 1 to (\d+)",
     lambda m: f"ওয়ার্ড (ward_no): ১ থেকে {bn_digits(m[1])}-এর মধ্যে নম্বর লিখুন"),
    (r"name_en or name_bn is required", "নাম লাগবে (name_en বা name_bn)"),
    (r"unknown colour_zone '(.*)'", lambda m: f"অঞ্চল (colour_zone) তালিকায় নেই: {m[1]}"),
    (r"repeated in the file", "ফাইলে দুবার আছে"),
]  # fmt: skip


def _match(rules: list[tuple[str, _Words]], text: str) -> str | None:
    for pattern, words in rules:
        if found := re.fullmatch(pattern, text):
            return words if isinstance(words, str) else words(found)
    return None


def in_bangla(note: str) -> str:
    """The note in Bangla; a note without Bangla words comes back as it is."""
    if isinstance(note, Note):
        return note.bn
    if whole := _match(_WHOLE, note):
        return whole
    column, colon, rest = note.partition(": ")
    if colon and (words := _match(_AFTER, rest)):
        return f"{_column(column)}: {words}"
    return note


def row_error(row: int, problems: list[str]) -> dict[str, Any]:
    """One row of an import report: the problems in English and in Bangla."""
    return {
        "row": row,
        "problems": [str(p) for p in problems],
        "problems_bn": [in_bangla(p) for p in problems],
    }
