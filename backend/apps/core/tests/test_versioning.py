import itertools
import random
from datetime import date, timedelta

import pytest
from django.db import transaction

from apps.core import versioning as v
from apps.core.exceptions import BusinessRuleError
from apps.core.models import RegulatoryRule

pytestmark = pytest.mark.django_db
TODAY = date(2026, 11, 20)
D = date.fromisoformat
CODE = "MIN_AGE"


def make(start, end=None, value=18):
    return RegulatoryRule.objects.create(
        code=CODE, value=value, effective_from=D(start), effective_to=D(end) if end else None
    )


def rows():
    return list(RegulatoryRule.objects.filter(code=CODE).order_by("effective_from"))


def spans():
    return [
        (
            r.effective_from.isoformat(),
            r.effective_to.isoformat() if r.effective_to else None,
            r.value,
        )
        for r in rows()
    ]


def change(new_from, value, actor=None):
    with transaction.atomic():
        current = v.lock_versions(RegulatoryRule, CODE)
        plan = v.plan_change(current, D(new_from), TODAY)
        v.apply_change(
            RegulatoryRule, current, plan, code=CODE, values={"value": value}, actor=actor
        )
    return plan


# ---------------------------------------------------------------- plan_change


def test_a_future_change_closes_the_current_version_and_opens_a_new_one():
    make("2026-10-29")
    plan = change("2026-12-01", 20)
    assert spans() == [("2026-10-29", "2026-12-01", 18), ("2026-12-01", None, 20)]
    assert plan.kind == "change" and plan.back_dated is False and plan.effective_to is None
    assert plan.adjusts[0].new_to == D("2026-12-01") and plan.adjusts[0].old_to is None


def test_a_change_between_two_versions_splits_the_segment_only():
    make("2026-10-29", "2026-12-01")
    make("2026-12-01", None, value=20)
    plan = change("2026-11-25", 19)
    assert spans() == [
        ("2026-10-29", "2026-11-25", 18),
        ("2026-11-25", "2026-12-01", 19),
        ("2026-12-01", None, 20),
    ]
    assert plan.effective_to == D("2026-12-01")


def test_a_version_cannot_start_on_the_same_day_as_the_current_one():
    make("2026-10-29")
    make_future = change("2026-11-20", 20)  # today: closes the old row, opens a row from today
    assert make_future.back_dated is False
    with pytest.raises(BusinessRuleError) as e:
        change("2026-11-20", 21)  # the row that started today cannot be replaced today
    assert e.value.data is not None
    assert e.value.code == "VERSION_START_EXISTS" and e.value.data["in_effect"] is True
    change("2026-11-21", 21)  # tomorrow is fine
    assert spans()[-1] == ("2026-11-21", None, 21)


def test_a_future_start_that_already_exists_is_reported_as_not_in_effect():
    make("2026-10-29", "2026-12-01")
    make("2026-12-01", None, value=20)
    with pytest.raises(BusinessRuleError) as e:
        v.plan_change(rows(), D("2026-12-01"), TODAY)
    assert e.value.data is not None
    assert e.value.code == "VERSION_START_EXISTS" and e.value.data["in_effect"] is False


def test_no_version_in_effect_on_the_date_is_refused():
    make("2026-10-29")
    with pytest.raises(BusinessRuleError) as e:
        v.plan_change(rows(), D("2026-01-01"), TODAY)
    assert e.value.code == "VERSION_NO_BASE"


def test_back_dating_is_flagged_for_the_caller_to_authorise():
    make("2026-10-29")
    plan = v.plan_change(rows(), D("2026-11-05"), TODAY)
    assert plan.back_dated is True
    assert v.plan_change(rows(), TODAY + timedelta(days=1), TODAY).back_dated is False
    assert v.plan_change(rows(), TODAY, TODAY).back_dated is False  # today is not the past


def test_planning_is_pure_and_writes_nothing(django_assert_num_queries):
    make("2026-10-29")
    current = rows()
    with django_assert_num_queries(0):
        plan = v.plan_change(current, D("2026-12-01"), TODAY)
        assert plan.as_dict()["adjusts"][0]["new_effective_to"] == "2026-12-01"
        assert plan.as_dict()["open_deadlines"] == []
    assert spans() == [("2026-10-29", None, 18)]


# ---------------------------------------------------------------- edit and delete


def test_only_future_versions_can_be_edited_or_deleted():
    make("2026-10-29", "2026-12-01")
    future = make("2026-12-01", None, value=20)
    with pytest.raises(BusinessRuleError) as e:
        v.plan_edit(rows(), rows()[0], None, TODAY)
    assert e.value.code == "VERSION_IN_EFFECT"
    with pytest.raises(BusinessRuleError) as e:
        v.plan_delete(rows(), rows()[0], TODAY)
    assert e.value.code == "VERSION_IN_EFFECT"
    with transaction.atomic():
        current = v.lock_versions(RegulatoryRule, CODE)
        plan = v.plan_edit(current, future, D("2026-12-10"), TODAY)
        v.apply_edit(current, future, plan, values={"value": 25}, actor=None)
    assert spans() == [("2026-10-29", "2026-12-10", 18), ("2026-12-10", None, 25)]


@pytest.mark.parametrize(
    "new_from", ["2026-11-20", "2026-11-10", "2026-10-29", "2026-12-31", "2027-02-01"]
)
def test_an_edited_start_must_stay_in_the_future_between_its_neighbours(new_from):
    make("2026-10-29", "2026-12-01")
    mid = make("2026-12-01", "2026-12-31", value=20)
    make("2026-12-31", None, value=22)
    with pytest.raises(BusinessRuleError) as e:
        v.plan_edit(rows(), mid, D(new_from), TODAY)
    assert e.value.code == "VERSION_RANGE_INVALID"


def test_deleting_a_future_version_reopens_the_previous_one():
    make("2026-10-29", "2026-12-01")
    make("2026-12-01", "2027-01-01", value=20)
    last = make("2027-01-01", None, value=22)
    with transaction.atomic():
        current = v.lock_versions(RegulatoryRule, CODE)
        middle = current[1]
        plan = v.plan_delete(current, middle, TODAY)
        v.apply_delete(current, middle, plan, actor=None)
    assert spans() == [("2026-10-29", "2027-01-01", 18), ("2027-01-01", None, 22)]
    assert RegulatoryRule.objects.filter(pk=last.pk).exists()
    with transaction.atomic():
        current = v.lock_versions(RegulatoryRule, CODE)
        v.apply_delete(current, current[1], v.plan_delete(current, current[1], TODAY), actor=None)
    assert spans() == [("2026-10-29", None, 18)]


# ---------------------------------------------------------------- invariants under random use


def test_random_sequences_never_overlap_or_leave_gaps():
    rng = random.Random(20261120)  # noqa: S311 (deterministic test data)
    make("2026-10-29")
    for step in range(120):
        current = rows()
        op = rng.choice(["change", "change", "edit", "delete"])
        day = TODAY + timedelta(days=rng.randint(-5, 120))
        try:
            with transaction.atomic():
                locked = v.lock_versions(RegulatoryRule, CODE)
                if op == "change":
                    plan = v.plan_change(locked, day, TODAY)
                    v.apply_change(
                        RegulatoryRule,
                        locked,
                        plan,
                        code=CODE,
                        values={"value": step % 90 + 1},
                        actor=None,
                    )
                else:
                    target = rng.choice(current)
                    if op == "edit":
                        plan = v.plan_edit(
                            locked, next(r for r in locked if r.pk == target.pk), day, TODAY
                        )
                        v.apply_edit(
                            locked,
                            next(r for r in locked if r.pk == target.pk),
                            plan,
                            values={"value": step % 90 + 1},
                            actor=None,
                        )
                    else:
                        plan = v.plan_delete(
                            locked, next(r for r in locked if r.pk == target.pk), TODAY
                        )
                        v.apply_delete(
                            locked, next(r for r in locked if r.pk == target.pk), plan, actor=None
                        )
        except BusinessRuleError:
            pass  # refused operations must leave everything untouched
        final = rows()
        assert final[0].effective_from == D("2026-10-29")
        assert (
            final[-1].effective_to is None and sum(1 for r in final if r.effective_to is None) == 1
        )
        for a, b in itertools.pairwise(final):
            assert a.effective_to == b.effective_from  # contiguous: no gap, no overlap
            assert a.effective_from < a.effective_to
