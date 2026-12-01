"""Effective-dated versions that are changed, never rewritten (ADR-017).

Used by regulatory rules and fee types: rows with ``code``, ``effective_from`` and ``effective_to``
(half-open ``[from, to)``, ``to`` NULL = open-ended) that must never overlap.

* **change**: the version in effect on ``new_from`` is closed at ``new_from`` and the new version
  runs until the next scheduled one. ``new_from`` must be after that version's own start (one that
  started today cannot be replaced today). ``new_from`` before today is *back-dating*; the
  caller decides who may do it.
* **edit / delete**: only versions that have not started yet (``effective_from > today``). Deleting
  reopens the previous version.
* Versions already in effect are never edited in place.

``plan_*`` functions are pure (they power ``dry_run``); ``apply_*`` do the writes with ``.save()``
so that cache signals fire. Callers wrap everything in ``transaction.atomic()`` after
``lock_versions``.
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from .exceptions import BusinessRuleError


@dataclass(frozen=True)
class Adjust:
    """A neighbouring version whose end date moves."""

    row_id: Any
    effective_from: date
    old_to: date | None
    new_to: date | None

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.row_id),
            "effective_from": self.effective_from.isoformat(),
            "old_effective_to": self.old_to.isoformat() if self.old_to else None,
            "new_effective_to": self.new_to.isoformat() if self.new_to else None,
        }


@dataclass(frozen=True)
class Plan:
    """What a change would do. ``open_deadlines`` (deadlines it would move) is always empty: not
    worked out yet (TODO.md, Follow-ups)."""

    kind: str  # "change" | "edit" | "delete"
    effective_from: date | None
    effective_to: date | None
    adjusts: tuple[Adjust, ...] = ()
    deletes: Any = None
    back_dated: bool = False
    open_deadlines: list[Any] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "effective_from": self.effective_from.isoformat() if self.effective_from else None,
            "effective_to": self.effective_to.isoformat() if self.effective_to else None,
            "adjusts": [a.as_dict() for a in self.adjusts],
            "deletes": str(self.deletes) if self.deletes else None,
            "back_dated": self.back_dated,
            "open_deadlines": list(self.open_deadlines),
        }


def lock_versions(model: Any, code: str) -> list[Any]:
    """All versions of one code, oldest first, locked for the rest of the transaction."""
    return list(model.objects.select_for_update().filter(code=code).order_by("effective_from"))


def containing(rows: list[Any], day: date) -> Any | None:
    for row in rows:
        if row.effective_from <= day and (row.effective_to is None or day < row.effective_to):
            return row
    return None


def previous_of(rows: list[Any], row: Any) -> Any | None:
    return next((r for r in rows if r.effective_to == row.effective_from), None)


def _error(code: str, **data: Any) -> BusinessRuleError:
    return BusinessRuleError.from_code(code, data=data or None)


def plan_change(rows: list[Any], new_from: date, today: date) -> Plan:
    current = containing(rows, new_from)
    if current is None:
        raise _error("VERSION_NO_BASE", effective_from=new_from.isoformat())
    if new_from == current.effective_from:
        raise _error(
            "VERSION_START_EXISTS",
            effective_from=new_from.isoformat(),
            in_effect=current.effective_from <= today,
        )
    return Plan(
        kind="change",
        effective_from=new_from,
        effective_to=current.effective_to,
        adjusts=(Adjust(current.pk, current.effective_from, current.effective_to, new_from),),
        back_dated=new_from < today,
    )


def plan_edit(rows: list[Any], row: Any, new_from: date | None, today: date) -> Plan:
    if row.effective_from <= today:
        raise _error("VERSION_IN_EFFECT")
    start = new_from or row.effective_from
    prev = previous_of(rows, row)
    lowest = prev.effective_from if prev else None
    if (
        start <= today
        or (lowest and start <= lowest)
        or (row.effective_to and start >= row.effective_to)
    ):
        raise _error("VERSION_RANGE_INVALID", effective_from=start.isoformat())
    adjusts: tuple[Adjust, ...] = ()
    if prev is not None and start != row.effective_from:
        adjusts = (Adjust(prev.pk, prev.effective_from, prev.effective_to, start),)
    return Plan(kind="edit", effective_from=start, effective_to=row.effective_to, adjusts=adjusts)


def plan_delete(rows: list[Any], row: Any, today: date) -> Plan:
    if row.effective_from <= today:
        raise _error("VERSION_IN_EFFECT")
    prev = previous_of(rows, row)
    adjusts: tuple[Adjust, ...] = ()
    if prev is not None:
        adjusts = (Adjust(prev.pk, prev.effective_from, prev.effective_to, row.effective_to),)
    return Plan(
        kind="delete",
        effective_from=row.effective_from,
        effective_to=row.effective_to,
        adjusts=adjusts,
        deletes=row.pk,
    )


def _apply_adjusts(rows: list[Any], plan: Plan, actor: Any) -> None:
    by_id = {r.pk: r for r in rows}
    for adj in plan.adjusts:
        row = by_id[adj.row_id]
        row.effective_to = adj.new_to
        row.stamp(actor)
        row.save()


def apply_change(
    model: Any, rows: list[Any], plan: Plan, *, code: str, values: dict[str, Any], actor: Any
) -> Any:
    """Close the current version and insert the new one (shrink first: the exclusion constraint
    is checked per statement)."""
    _apply_adjusts(rows, plan, actor)
    new = model(
        code=code, effective_from=plan.effective_from, effective_to=plan.effective_to, **values
    )
    new.stamp(actor)
    new.save()
    return new


def apply_edit(rows: list[Any], row: Any, plan: Plan, *, values: dict[str, Any], actor: Any) -> Any:
    """Edit a future version. The order keeps the ranges disjoint at every statement: a later start
    shrinks this version first, then the previous one grows; an earlier start does the reverse."""
    others = [r for r in rows if r.pk != row.pk]
    moves_later = plan.effective_from is not None and plan.effective_from > row.effective_from
    if not moves_later:
        _apply_adjusts(others, plan, actor)
    for key, value in values.items():
        setattr(row, key, value)
    row.effective_from = plan.effective_from
    row.stamp(actor)
    row.save()
    if moves_later:
        _apply_adjusts(others, plan, actor)
    return row


def apply_delete(rows: list[Any], row: Any, plan: Plan, *, actor: Any) -> None:
    row.delete()  # free its range before the previous version grows into it
    _apply_adjusts([r for r in rows if r.pk != row.pk], plan, actor)
