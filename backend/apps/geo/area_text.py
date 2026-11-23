"""Pure helpers for areas: name normalisation, the per-ward text box parser and the diff.

The text box has one area per line, ``English name | বাংলা নাম`` (either part may be left out).
"""

import re
import unicodedata
from dataclasses import dataclass, field

_BN_TO_EN_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
_BANGLA = re.compile(r"[ঀ-৿]")
_LATIN = re.compile(r"[A-Za-z]")


def normalise(text: str) -> str:
    """Lower-case, Bangla digits → ASCII, no spaces/punctuation: "Block - 2" == "block২"."""
    text = unicodedata.normalize("NFKC", text).translate(_BN_TO_EN_DIGITS).casefold()
    # keep letters, marks (Bangla vowel signs and the virama are marks!) and digits only
    return "".join(ch for ch in text if unicodedata.category(ch)[0] in "LMN")


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", text)).strip()


def has_bangla(text: str) -> bool:
    return bool(_BANGLA.search(text))


@dataclass(frozen=True)
class Line:
    name_en: str
    name_bn: str
    number: int  # 1-based line in the text box

    @property
    def keys(self) -> tuple[str, str]:
        return normalise(self.name_en), normalise(self.name_bn)


@dataclass
class Parsed:
    lines: list[Line] = field(default_factory=list)
    duplicates: list[int] = field(default_factory=list)  # line numbers dropped as repeats
    invalid: list[int] = field(default_factory=list)  # lines with no usable name


def parse_text(text: str) -> Parsed:
    """Parse the text box. Bangla-only and English-only lines are fine; blank lines are skipped;
    a repeated name (same normalised English or Bangla) is reported and dropped."""
    out = Parsed()
    seen_en: set[str] = set()
    seen_bn: set[str] = set()
    for number, raw in enumerate(text.splitlines(), start=1):
        raw = raw.strip()
        if not raw:
            continue
        left, sep, right = raw.partition("|")
        left, right = clean(left), clean(right)
        if not sep:  # a single name: decide by script
            en, bn = ("", left) if has_bangla(left) and not _LATIN.search(left) else (left, "")
        elif has_bangla(left) and not has_bangla(right) and not _LATIN.search(left):
            en, bn = right, left  # written the other way round: "বাংলা | English"
        else:
            en, bn = left, right
        if not en and not bn:
            out.invalid.append(number)
            continue
        line = Line(en, bn, number)
        ken, kbn = line.keys
        if (ken and ken in seen_en) or (not ken and kbn and kbn in seen_bn):
            out.duplicates.append(number)
            continue
        seen_en.add(ken) if ken else None
        if kbn:
            seen_bn.add(kbn)
        out.lines.append(line)
    return out


@dataclass
class Diff:
    added: list[Line] = field(default_factory=list)
    renamed: list[tuple[str, Line]] = field(default_factory=list)  # (area id, new line)
    reactivated: list[tuple[str, Line]] = field(default_factory=list)
    deactivated: list[str] = field(default_factory=list)  # area ids
    unchanged: int = 0


def diff_lines(existing: list[tuple[str, str, str, bool]], parsed: list[Line]) -> Diff:
    """Compare ``(id, name_en, name_bn, is_active)`` rows with the typed lines.

    A line matches an existing area by normalised English name, else by normalised Bangla name.
    A match with a different other-language name is a rename; a match on an inactive area
    re-activates it; an active area that no line matches is deactivated (kept for history).
    """
    by_en = {normalise(en): (i, en, bn, act) for i, en, bn, act in existing if normalise(en)}
    by_bn = {normalise(bn): (i, en, bn, act) for i, en, bn, act in existing if normalise(bn)}
    out = Diff()
    kept: set[str] = set()
    for line in parsed:
        ken, kbn = line.keys
        hit = by_en.get(ken) if ken else None
        if hit is None and kbn:
            hit = by_bn.get(kbn)
        if hit is None or hit[0] in kept:
            out.added.append(line)
            continue
        area_id, en, bn, active = hit
        kept.add(area_id)
        if not active:
            out.reactivated.append((area_id, line))
        elif (clean(en) != line.name_en and line.name_en) or (
            clean(bn) != line.name_bn and line.name_bn
        ):
            out.renamed.append((area_id, line))
        else:
            out.unchanged += 1
    out.deactivated = [i for i, _, _, act in existing if act and i not in kept]
    return out
