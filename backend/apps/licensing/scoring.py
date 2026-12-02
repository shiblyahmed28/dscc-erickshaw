"""Scoring of a checklist run (X3.3): plain functions over plain values, no database.

* YES_NO: ``weight`` points for yes, 0 for no. A mandatory "no" fails the section.
* SCORE: ``score * weight`` of ``max_score * weight``.
* NUMBER: ``weight`` points inside the limits, 0 outside. A mandatory reading outside fails.
* TEXT: not scored.

A section passes when no mandatory item fails and its percent reaches its pass mark (when it has
one). The run passes when every section passes and the overall percent reaches the overall mark
(when there is one). A part with nothing to score counts as 100 percent.
"""

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from .enums import ChecklistItemType

HUNDRED = Decimal("100")
ZERO = Decimal("0")
CENT = Decimal("0.01")


@dataclass(frozen=True)
class Item:
    key: str
    item_type: str
    weight: Decimal = Decimal("1")
    max_score: Decimal | None = None
    low: Decimal | None = None  # the limits in force (already read from the settings)
    high: Decimal | None = None
    mandatory: bool = True
    # the answer
    yes: bool | None = None
    number: Decimal | None = None
    text: str = ""


@dataclass(frozen=True)
class Section:
    key: str
    items: tuple[Item, ...]
    pass_mark: Decimal | None = None


@dataclass(frozen=True)
class ItemResult:
    points: Decimal
    max_points: Decimal
    passed: bool | None  # None: not judged (text, or an unanswered optional item)


@dataclass
class SectionResult:
    key: str
    points: Decimal = ZERO
    max_points: Decimal = ZERO
    percent: Decimal = HUNDRED
    pass_mark: Decimal | None = None
    passed: bool = True
    failed_items: list[str] = field(default_factory=list)


@dataclass
class RunResult:
    items: dict[tuple[str, str], ItemResult]
    sections: list[SectionResult]
    points: Decimal
    max_points: Decimal
    percent: Decimal
    pass_mark: Decimal | None
    passed: bool


def within(value: Decimal, low: Decimal | None, high: Decimal | None) -> bool:
    return (low is None or value >= low) and (high is None or value <= high)


def percent_of(points: Decimal, max_points: Decimal) -> Decimal:
    if max_points <= ZERO:
        return HUNDRED
    return (points * HUNDRED / max_points).quantize(CENT, rounding=ROUND_HALF_UP)


def score_item(item: Item) -> ItemResult:
    if item.item_type == ChecklistItemType.TEXT:
        return ItemResult(ZERO, ZERO, None)
    if item.item_type == ChecklistItemType.SCORE:
        top = (item.max_score or ZERO) * item.weight
        if item.number is None:  # unanswered: nothing earned of what could be
            return ItemResult(ZERO, top, None)
        return ItemResult(item.number * item.weight, top, True)
    if item.item_type == ChecklistItemType.YES_NO:
        if item.yes is None:
            return ItemResult(ZERO, item.weight, None)
        return ItemResult(item.weight if item.yes else ZERO, item.weight, item.yes)
    if item.number is None:
        return ItemResult(ZERO, item.weight, None)
    ok = within(item.number, item.low, item.high)
    return ItemResult(item.weight if ok else ZERO, item.weight, ok)


def score(sections: tuple[Section, ...], overall_mark: Decimal | None = None) -> RunResult:
    items: dict[tuple[str, str], ItemResult] = {}
    out: list[SectionResult] = []
    for section in sections:
        result = SectionResult(key=section.key, pass_mark=section.pass_mark)
        for item in section.items:
            scored = score_item(item)
            items[(section.key, item.key)] = scored
            result.points += scored.points
            result.max_points += scored.max_points
            if item.mandatory and scored.passed is False:
                result.failed_items.append(item.key)
        result.percent = percent_of(result.points, result.max_points)
        below = section.pass_mark is not None and result.percent < section.pass_mark
        result.passed = not result.failed_items and not below
        out.append(result)
    points = sum((s.points for s in out), ZERO)
    top = sum((s.max_points for s in out), ZERO)
    percent = percent_of(points, top)
    passed = all(s.passed for s in out) and (overall_mark is None or percent >= overall_mark)
    return RunResult(items, out, points, top, percent, overall_mark, passed)
