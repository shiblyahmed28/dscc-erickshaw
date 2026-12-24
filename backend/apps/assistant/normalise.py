"""Turn a typed question into comparable tokens (X10.5).

Steps: Unicode NFC, lower case, Bangla digits to ASCII, punctuation removed, a light stemmer for
each language, then **concept tokens** from ``data/synonyms.json`` (so "রেজিস্ট্রেশন", "নিবন্ধন",
"registering" and "reg" all become ``registration``) and the stop words are dropped. The synonym
lists are data, not code: the bank's editors add a variant there.
"""

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA = Path(__file__).parent / "data"
BN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_BN_RANGE = re.compile(r"[ঀ-৿]")
_PUNCT = re.compile(r"[^\w\sঀ-৿.\-/]", re.UNICODE)
_ZERO_WIDTH = re.compile("[​‌‍﻿]")

# longest first; a suffix is cut only when a stem of at least ``min`` letters is left
_BN_SUFFIXES: tuple[tuple[str, int], ...] = (
    ("গুলোর", 2), ("গুলোতে", 2), ("গুলোকে", 2), ("গুলো", 2), ("গুলির", 2), ("গুলি", 2),
    ("য়ের", 3), ("দের", 3), ("ের", 2), ("টির", 3), ("টিকে", 3), ("টিতে", 3), ("খানা", 3),
    ("কে", 3), ("তে", 3), ("টি", 3), ("টা", 3), ("রা", 3), ("র", 3), ("য়", 3), ("ে", 3),
)  # fmt: skip


def to_ascii_digits(text: str) -> str:
    return text.translate(BN_DIGITS)


def is_bangla(text: str) -> bool:
    return _BN_RANGE.search(text) is not None


def detect_language(text: str, preferred: str | None = None) -> str:
    """The user's own choice wins; otherwise Bangla script means ``bn`` and anything else ``en``."""
    if preferred in ("bn", "en"):
        return preferred
    return "bn" if is_bangla(text) else "en"


def clean(text: str) -> str:
    """NFC, lower case, ASCII digits, no zero-width marks, no punctuation (a dot, a dash and a
    slash stay: they are inside application and registration numbers)."""
    text = unicodedata.normalize("NFC", text or "")
    text = _ZERO_WIDTH.sub("", text).lower().translate(BN_DIGITS)
    text = text.replace("।", " ").replace("॥", " ")
    text = _PUNCT.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip(" .-/")


def stem(token: str) -> str:
    if _BN_RANGE.search(token):
        for suffix, minimum in _BN_SUFFIXES:
            if token.endswith(suffix) and len(token) - len(suffix) >= minimum:
                return token[: -len(suffix)]
        return token
    if len(token) <= 3 or token.isdigit():
        return token
    for suffix in ("ing", "ed", "es", "s"):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            base = token[: -len(suffix)]
            if suffix in ("ing", "ed") and len(base) > 3 and base[-1] == base[-2]:
                base = base[:-1]
            return base
    return token


@lru_cache(maxsize=1)
def _synonyms() -> tuple[dict[str, str], dict[tuple[str, ...], str]]:
    """``(single token -> concept, phrase tokens -> concept)`` built from ``synonyms.json``."""
    raw: dict[str, list[str]] = json.loads((DATA / "synonyms.json").read_text("utf-8"))
    single: dict[str, str] = {}
    phrases: dict[tuple[str, ...], str] = {}
    for concept, variants in raw.items():
        for variant in [concept, *variants]:
            tokens = tuple(clean(variant).split())
            if len(tokens) == 1:
                single[tokens[0]] = concept
                single[stem(tokens[0])] = concept
            elif tokens:
                phrases[tokens] = concept
                phrases[tuple(stem(t) for t in tokens)] = concept
    return single, phrases


@lru_cache(maxsize=1)
def stopwords() -> frozenset[str]:
    raw: dict[str, list[str]] = json.loads((DATA / "stopwords.json").read_text("utf-8"))
    return frozenset(clean(w) for words in raw.values() for w in words)


def _expand(concept: str) -> list[str]:
    """A concept may stand for several tokens (``fitness+inspection``)."""
    return concept.split("+")


def concept_tokens(text: str) -> list[str]:
    """The comparable tokens of ``text``: concepts and stems, stop words removed, order kept."""
    single, phrases = _synonyms()
    raw = clean(text).split()
    out: list[str] = []
    stop_raw = stopwords()
    i = 0
    longest = max((len(p) for p in phrases), default=1)
    while i < len(raw):
        for size in range(min(longest, len(raw) - i), 1, -1):
            chunk = tuple(raw[i : i + size])
            found = phrases.get(chunk) or phrases.get(tuple(stem(t) for t in chunk))
            if found:
                out.extend(_expand(found))
                i += size
                break
        else:
            token = raw[i]
            if token not in stop_raw:  # "আমার" is a stop word before it is stemmed
                out.extend(_expand(single.get(token) or single.get(stem(token)) or stem(token)))
            i += 1
    stop = stopwords()
    return [t for t in out if t and t not in stop]


def numbers_in(text: str) -> list[str]:
    """Digit runs of the text with Bangla digits turned into ASCII (used to find a number)."""
    return re.findall(r"\d+", to_ascii_digits(text))


def has_long_digit_run(text: str, length: int = 10) -> bool:
    """True when the text holds ``length`` or more digits in a row (a NID or a phone number),
    also when the digits are separated by spaces or dashes, or by commas or slashes between groups
    of three or more (an amount such as 1,50,000 is not joined)."""
    flat = re.sub(r"(?<=\d)[\s\-.](?=\d)", "", to_ascii_digits(text or ""))
    flat = re.sub(r"(?<=\d{3})[,/](?=\d{3})", "", flat)
    return re.search(rf"\d{{{length},}}", flat) is not None


def info() -> dict[str, Any]:
    single, phrases = _synonyms()
    return {
        "concepts": len(set(single.values()) | set(phrases.values())),
        "stopwords": len(stopwords()),
    }
