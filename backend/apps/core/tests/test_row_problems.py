"""X18 B-108: every note of an import check has Bangla words."""

import re
from pathlib import Path

import pytest
from django.conf import settings

from apps.core.row_problems import Note, in_bangla, row_error

SOURCES = ("fleet/chassis_import.py", "fleet/submissions.py", "geo/area_services.py")
# every text handed to ``problems`` or ``notes``, with its f-string parts
WRITTEN = re.compile(
    r'(?:problems|notes)\.append\(\s*f?"([^"]+)"|\bnote = f"([^"]+)"|\)\.append\(\s*f"([^"]+)"'
)
SAMPLES = {"{k}": "chassis", "{label}": "length_mm", "{column}": "controller_no"}


def _notes() -> list[str]:
    found = []
    for name in SOURCES:
        text = (Path(settings.BASE_DIR) / "apps" / name).read_text(encoding="utf-8")
        for groups in WRITTEN.findall(text):
            note = next(g for g in groups if g)
            for part, value in SAMPLES.items():
                note = note.replace(part, value)
            found.append(re.sub(r"\{[^}]*\}", "3", note))
    return found


def test_every_note_the_imports_write_has_bangla_words():
    notes = _notes()
    assert len(notes) >= 26  # the pattern still finds them
    left = [n for n in notes if in_bangla(n) == n]
    assert left == []


@pytest.mark.parametrize(
    ("note", "bangla"),
    [
        ("controller_no: required", "কন্ট্রোলার নম্বর (controller_no): দিতে হবে"),
        ("chassis_no: repeated in the file (row 12)",
         "চেসিস নম্বর (chassis_no): ফাইলে দুবার আছে (সারি ১২)"),
        ("model L1: over the quota (0 places left)", "মডেল L1: কোটা ছাড়িয়ে গেছে (বাকি ০টি)"),
        ("something new", "something new"),
        (Note("Seats do not match.", "আসন মেলেনি।"), "আসন মেলেনি।"),
    ],
)  # fmt: skip
def test_the_words(note, bangla):
    assert in_bangla(note) == bangla


def test_a_row_carries_both_languages():
    assert row_error(4, ["year: not a valid year"]) == {
        "row": 4,
        "problems": ["year: not a valid year"],
        "problems_bn": ["সাল (year): সালটি ঠিক নয়"],
    }
