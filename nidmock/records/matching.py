"""NID and name matching for the mock portal (R3.3 §4).

NID: exact after normalising Bangla digits. Names: Unicode-normalised, case-folded, without
punctuation, honorifics (Md., Mst., মোঃ, মোছাঃ, Mohammad variants) and extra spaces. Date of birth:
exact.
"""

import re
import unicodedata
from datetime import date

_BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_PUNCT = re.compile(r"[.,;:'\"()\[\]\-_/\\ঃ‌‍]")
# compared after the punctuation above (including the visarga ঃ) is removed
HONORIFICS = {
    "md", "mohd", "mohammad", "mohammed", "muhammad", "muhammed", "mohamad",
    "mst", "mosammat", "mosa", "mrs", "mr", "ms", "janab", "begum",
    "মো", "মোহাম্মদ", "মুহাম্মদ", "মোহাম্মাদ", "মোছা", "মোসা", "মোছাম্মৎ", "মোসাম্মৎ", "মোছাম্মাৎ",
}  # fmt: skip

FIELDS = ("name_bn", "name_en", "father_name", "mother_name", "date_of_birth")


def normalise_nid(raw: object) -> str:
    return re.sub(r"\D", "", str(raw or "").translate(_BANGLA_DIGITS))


def normalise_name(raw: object) -> str:
    text = unicodedata.normalize("NFKC", str(raw or "")).casefold()
    tokens = [t for t in _PUNCT.sub(" ", text).split() if t not in HONORIFICS]
    return " ".join(tokens)


def names_match(submitted: object, *on_record: str) -> bool:
    """True when the submitted name equals any of the record's spellings once normalised."""
    wanted = normalise_name(submitted)
    return bool(wanted) and any(wanted == normalise_name(r) for r in on_record if r)


def verify(record, submitted: dict) -> dict:
    """Compare what the caller sent with ``record`` (a NidRecord or None).

    ``{result, matched[], mismatched[{field, submitted, on_record}]}``; only fields the caller
    sent are compared.
    """
    if record is None:
        return {"result": "NOT_FOUND", "matched": [], "mismatched": []}
    if record.status == "BLOCKED":
        return {"result": "BLOCKED", "matched": [], "mismatched": []}
    matched: list[str] = []
    mismatched: list[dict] = []

    def check(field: str, given: object, ok: bool, on_record: str) -> None:
        if ok:
            matched.append(field)
        else:
            mismatched.append(
                {"field": field, "submitted": str(given), "on_record": on_record}
            )

    for field, on_record in (
        ("name_bn", (record.name_bn,)),
        ("name_en", (record.name_en,)),
        ("father_name", (record.father_name_bn, record.father_name_en)),
        ("mother_name", (record.mother_name_bn, record.mother_name_en)),
    ):
        given = submitted.get(field)
        if given in (None, ""):
            continue
        check(
            field,
            given,
            names_match(given, *on_record),
            next((r for r in on_record if r), ""),
        )
    dob = submitted.get("date_of_birth")
    if dob not in (None, ""):
        try:
            ok = date.fromisoformat(str(dob)[:10]) == record.date_of_birth
        except ValueError:
            ok = False
        check("date_of_birth", dob, ok, record.date_of_birth.isoformat())
    return {
        "result": "PARTIAL" if mismatched else "VERIFIED",
        "matched": matched,
        "mismatched": mismatched,
    }
