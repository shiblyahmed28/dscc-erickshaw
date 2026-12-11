"""X14: the things in a message that point at one record (a NID, a mobile, an application,
registration, plate, chassis or licence number). Pure text work: nothing is looked up here.

Both assistants use it. The officer assistant looks the identifier up with the officer's own
rights; the citizen assistant only asks "is this the caller's own?" and otherwise refuses.
"""

import re
import unicodedata
from dataclasses import dataclass

from apps.iam.contact import ContactError, normalise_mobile

from .normalise import to_ascii_digits

MOBILE = "mobile"
NID = "nid"
CODE = "code"  # letters and digits: application, registration, licence, chassis … numbers
NUMBER = "number"  # a long run of digits that is none of the above (a plate, a serial)
NID_LENGTHS = (10, 13, 17)
MIN_DIGITS = 6

_ZERO_WIDTH = re.compile("[​‌‍﻿]")
_DATE = re.compile(r"\b(?:\d{1,2}[/.-]\d{1,2}[/.-]\d{4}|\d{4}-\d{1,2}-\d{1,2})\b")
# an amount of money is not an identifier
_AMOUNT = re.compile(r"(?:৳|\btk\.?|\btaka\b|\bbdt\b)\s*[\d,]+|[\d,]+\s*(?:৳|টাকা|\btaka\b|\btk\b)")
# a legal citation ("S.R.O. 384-Law/2026") is not one either
_CITATION = re.compile(r"\b\d{1,4}-(?:LAW|আইন)/\d{4}\b")
_CODE = re.compile(r"(?<![A-Z0-9])[A-Z0-9]+(?:[-/][A-Z0-9]+)*(?![A-Z0-9])")
_SPLIT_DIGITS = re.compile(r"(?<=\d)[\s\-.]+(?=\d)")
_MOBILE = re.compile(r"(?<!\d)(?:\+?88)?01\d{9}(?!\d)")
_DIGITS = re.compile(rf"(?<!\d)\d{{{MIN_DIGITS},}}(?!\d)")
# an old short plate: a series letter and its number, "GA-0001" or "গ-০০০১"
_PLATE = re.compile(r"(?<![A-Z0-9])(?:[A-Z]{1,2}|[ক-হ])-\d{3,}(?!\d)")


@dataclass(frozen=True)
class Identifier:
    kind: str
    value: str  # as it is looked up: ASCII digits, upper case, a mobile as +880…

    @property
    def key(self) -> str:
        return compact(self.value)


def compact(text: str) -> str:
    """Letters and digits only, upper case, ASCII digits: how two spellings are compared."""
    return re.sub(r"[^A-Z0-9]", "", to_ascii_digits(str(text or "")).upper())


def _drop_amount(match: re.Match[str]) -> str:
    """ "500000 taka" goes; "01712345678 টাকা বকেয়া" keeps its number (a mobile or a NID)."""
    said = match.group(0)
    digits = re.sub(r"\D", "", said)
    if "," not in said and (len(digits) in NID_LENGTHS or _MOBILE.fullmatch(digits)):
        return said
    return " "


def prepare(message: str) -> str:
    text = unicodedata.normalize("NFKC", message or "")  # fullwidth digits too
    text = _ZERO_WIDTH.sub("", to_ascii_digits(text))
    text = _AMOUNT.sub(_drop_amount, _DATE.sub(" ", text).lower())
    return _CITATION.sub(" ", text.upper())


def find(message: str) -> list[Identifier]:
    text = prepare(message)
    found: list[Identifier] = []

    def take(kind: str, value: str, span: tuple[int, int]) -> None:
        nonlocal text
        found.append(Identifier(kind, value))
        text = text[: span[0]] + " " * (span[1] - span[0]) + text[span[1] :]

    # codes first (their digits must not be read again as a phone or a NID)
    for match in list(_CODE.finditer(text)):
        token = match.group(0)
        figures = sum(c.isdigit() for c in token)
        if figures >= 3 and any(c.isalpha() for c in token) and len(compact(token)) >= MIN_DIGITS:
            take(CODE, token, match.span())
    for match in list(_PLATE.finditer(text)):
        take(NUMBER, match.group(0), match.span())
    # then digits: spaces and dashes inside a number do not hide it
    text = _SPLIT_DIGITS.sub("", text)
    for match in list(_MOBILE.finditer(text)):
        try:
            take(MOBILE, normalise_mobile(match.group(0)), match.span())
        except ContactError:
            continue
    for match in list(_DIGITS.finditer(text)):
        digits = match.group(0)
        take(NID if len(digits) in NID_LENGTHS else NUMBER, digits, match.span())
    return found
