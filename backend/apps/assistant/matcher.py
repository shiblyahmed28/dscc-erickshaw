# ruff: noqa: RUF002
"""Match a question to the bank (X10.5). Standard library only (``difflib``).

A question is compared with every asking variant of every entry. A question made mostly of words
the bank has never seen is scaled down (it is not about this system). The score (0–100) blends

* the **weighted token overlap** of the concept tokens (a rare token counts more than a common one:
  weights come from how many variants hold it); a token that is not found but is a near spelling of
  one that is (``difflib`` ratio ≥ 0.86, five letters or more) counts as 0.8 of a match, and
* the **string similarity** of the normalised texts (``SequenceMatcher``).

The best variant of an entry is its score; the entries are ranked. The caller applies the
confidence threshold (``ASSISTANT_MIN_CONFIDENCE``).
"""

import json
import math
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache

from . import bank
from .normalise import DATA, concept_tokens

FUZZY_RATIO = 0.86
FUZZY_MIN_LENGTH = 5
UNKNOWN_WEIGHT = math.log(1 + 400)  # a word the bank never uses is the rarest word there is
UNKNOWN_FREE = 0.15  # up to this share of unknown words (a polite filler) costs nothing
UNKNOWN_COST = 0.9
OVERLAP_WEIGHT = 0.8


@dataclass(frozen=True)
class Candidate:
    entry: bank.Entry
    score: float  # 0..100
    variant: str


@dataclass(frozen=True)
class _Variant:
    entry: bank.Entry
    text: str
    tokens: tuple[str, ...]


@lru_cache(maxsize=1)
def _classes() -> tuple[frozenset[str], frozenset[str], float, float]:
    """Domain knowledge in ``data/weights.json``: a topic word (garage, fine, plate…) decides what
    a question is about, so it counts more; a generic word (application, vehicle, pay…) fits almost
    every question, so it counts less."""
    raw = json.loads((DATA / "weights.json").read_text("utf-8"))
    return (
        frozenset(raw["generic"]),
        frozenset(raw["topic"]),
        float(raw["generic_factor"]),
        float(raw["topic_factor"]),
    )


@lru_cache(maxsize=2)
def _index(lang: str) -> tuple[tuple[_Variant, ...], dict[str, float]]:
    variants: list[_Variant] = []
    for entry in bank.load(lang):
        for q in entry.questions:
            tokens = tuple(concept_tokens(q))
            if tokens:
                variants.append(_Variant(entry, " ".join(tokens), tokens))
    document_frequency: Counter[str] = Counter()
    for v in variants:
        document_frequency.update(set(v.tokens))
    total = max(len(variants), 1)
    generic, topic, low, high = _classes()
    weights = {}
    for t, n in document_frequency.items():
        w = math.log(1 + total / n)
        weights[t] = w * (low if t in generic else high if t in topic else 1.0)
    return tuple(variants), weights


def clear_cache() -> None:
    _index.cache_clear()


def _weight(token: str, weights: dict[str, float]) -> float:
    return weights.get(token, UNKNOWN_WEIGHT)


def _correct(query: tuple[str, ...], weights: dict[str, float]) -> tuple[str, ...]:
    """A word the bank does not know, but which is a near spelling (``difflib``) of one it does,
    is read as that word (``registraton`` is ``registration``)."""
    out = []
    for token in query:
        if token not in weights and len(token) >= FUZZY_MIN_LENGTH:
            near = max(weights, key=lambda w: SequenceMatcher(None, token, w).ratio(), default="")
            if near and SequenceMatcher(None, token, near).ratio() >= FUZZY_RATIO:
                token = near
        out.append(token)
    return tuple(out)


def _overlap(query: tuple[str, ...], variant: _Variant, weights: dict[str, float]) -> float:
    q, v = set(query), set(variant.tokens)
    got = 0.0
    for token in q:
        if token in v:
            got += _weight(token, weights)
        else:
            best = max((SequenceMatcher(None, token, w).ratio() for w in v), default=0.0)
            if best >= FUZZY_RATIO and len(token) >= FUZZY_MIN_LENGTH:
                got += OVERLAP_WEIGHT * _weight(token, weights)
    want_q = sum(_weight(t, weights) for t in q)
    want_v = sum(_weight(t, weights) for t in v)
    if not want_q or not want_v:
        return 0.0
    # how much of the question is covered, and how much of the variant is covered
    return got / math.sqrt(want_q * want_v)


def rank(
    message: str, lang: str, *, audiences: tuple[str, ...] = ("all",), top: int = 5
) -> list[Candidate]:
    """The best entries for ``message``, best first; only entries of the given audiences."""
    variants, weights = _index(lang)
    query = _correct(tuple(concept_tokens(message)), weights)
    if not query:
        return []
    text = " ".join(query)
    total = sum(_weight(t, weights) for t in set(query))
    unknown = sum(UNKNOWN_WEIGHT for t in set(query) if t not in weights)
    # a question that is mostly words the bank has never seen is not about this system
    outside = 1 - UNKNOWN_COST * max(0.0, unknown / total - UNKNOWN_FREE) if total else 1.0
    best: dict[str, Candidate] = {}
    for v in variants:
        if v.entry.audience not in audiences:
            continue
        overlap = _overlap(query, v, weights)
        if overlap <= 0.0:
            continue
        ratio = SequenceMatcher(None, text, v.text).ratio()
        score = 100 * min(1.0, 0.75 * overlap + 0.25 * ratio) * outside
        if v.entry.id not in best or score > best[v.entry.id].score:
            best[v.entry.id] = Candidate(v.entry, score, v.text)
    return sorted(best.values(), key=lambda c: -c.score)[:top]
