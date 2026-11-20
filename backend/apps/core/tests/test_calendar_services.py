import hashlib
from datetime import date, timedelta

import pytest
from django.utils import timezone

from apps.core import calendar, storage
from apps.core.calendar_services import import_calendar_csv, remove_working_day, set_working_day
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, File, WorkingDay

pytestmark = pytest.mark.django_db
HEADER = "date,is_working_day,note_bn,note_en\n"


def today():
    return timezone.localdate()


def next_weekday(wd, after=None):
    """The first date after ``after`` (default: 10 days from now) with weekday ``wd`` (Mon=0)."""
    d = (after or today() + timedelta(days=10)) + timedelta(days=1)
    while d.weekday() != wd:
        d += timedelta(days=1)
    return d


@pytest.fixture
def csv_file(monkeypatch):
    """``make(text)`` stores a CSV as an IMPORT file (the object store is replaced by a dict)."""
    store: dict[str, bytes] = {}
    monkeypatch.setattr(
        storage, "read_object", lambda key, *, max_bytes: store[key][: max_bytes + 1]
    )

    def make(text, purpose="IMPORT"):
        data = text.encode("utf-8")
        key = f"import/{len(store)}.csv"
        store[key] = data
        return File.objects.create(
            bucket="b",
            object_key=key,
            original_name="holidays.csv",
            mime_type="text/csv",
            size_bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
            purpose=purpose,
        )

    return make


# ---------------------------------------------------------------- single dates


def test_a_future_holiday_moves_working_day_results(admin_user):
    monday = next_weekday(0)
    start = monday - timedelta(days=1)  # Sunday
    assert calendar.add_working_days(start, 1) == monday
    set_working_day(
        actor=admin_user,
        day=monday,
        is_working_day=False,
        reason="Public holiday",
        note_en="Test holiday",
        note_bn="পরীক্ষা ছুটি",
    )
    assert calendar.add_working_days(start, 1) == monday + timedelta(days=1)
    row = WorkingDay.objects.get(pk=monday)
    assert row.is_working_day is False and row.note_en == "Test holiday"
    audit = AuditLog.objects.get(entity="core.working_day")
    assert audit.entity_id == monday.isoformat() and audit.before is None
    assert audit.after["is_working_day"] is False and audit.after["reason"] == "Public holiday"


def test_a_special_working_day_on_a_weekend_is_stored(admin_user):
    friday = next_weekday(4)
    assert calendar.is_working_day(friday) is False
    set_working_day(actor=admin_user, day=friday, is_working_day=True, reason="Special working day")
    assert calendar.is_working_day(friday) is True and WorkingDay.objects.filter(pk=friday).exists()


def test_a_setting_equal_to_the_default_week_removes_the_exception(admin_user):
    monday = next_weekday(0)
    set_working_day(actor=admin_user, day=monday, is_working_day=False, reason="holiday")
    assert (
        set_working_day(actor=admin_user, day=monday, is_working_day=True, reason="cancelled")
        is None
    )
    assert not WorkingDay.objects.filter(pk=monday).exists() and calendar.is_working_day(monday)
    saturday = next_weekday(5)
    assert (
        set_working_day(actor=admin_user, day=saturday, is_working_day=False, reason="already off")
        is None
    )
    assert not WorkingDay.objects.filter(pk=saturday).exists()  # no redundant row
    assert (
        AuditLog.objects.filter(entity="core.working_day", entity_id=saturday.isoformat()).count()
        == 0
    )


def test_remove_working_day_goes_back_to_the_week_rule(admin_user):
    friday = next_weekday(4)
    set_working_day(actor=admin_user, day=friday, is_working_day=True, reason="special")
    remove_working_day(actor=admin_user, day=friday, reason="not needed")
    assert (
        not WorkingDay.objects.filter(pk=friday).exists()
        and calendar.is_working_day(friday) is False
    )
    assert (
        AuditLog.objects.get(entity_id=friday.isoformat(), before__is_working_day=True).after[
            "removed"
        ]
        is True
    )


def test_a_reason_is_required(admin_user):
    with pytest.raises(BusinessRuleError) as e:
        set_working_day(actor=admin_user, day=next_weekday(0), is_working_day=False, reason=" ")
    assert e.value.code == "REASON_REQUIRED"


def test_past_dates_are_locked_for_admins_but_open_to_a_super_admin(admin_user, super_admin_user):
    yesterday = today() - timedelta(days=1)
    with pytest.raises(BusinessRuleError) as e:
        set_working_day(
            actor=admin_user,
            day=yesterday,
            is_working_day=yesterday.weekday() in calendar.WEEKEND_DAYS,
            reason="oops",
        )
    assert e.value.code == "CALENDAR_PAST_LOCKED"
    with pytest.raises(BusinessRuleError):
        remove_working_day(actor=admin_user, day=yesterday, reason="oops")
    flip = yesterday.weekday() in calendar.WEEKEND_DAYS
    set_working_day(
        actor=super_admin_user,
        day=yesterday,
        is_working_day=flip,
        reason="Correction of an old entry",
    )
    assert WorkingDay.objects.filter(pk=yesterday).exists()
    set_working_day(
        actor=admin_user, day=today(), is_working_day=flip, reason="today is not the past"
    )


# ---------------------------------------------------------------- CSV import


def test_a_clean_csv_previews_then_commits_all_rows(admin_user, csv_file):
    monday, friday = next_weekday(0), next_weekday(4)
    sunday = next_weekday(6)
    f = csv_file(
        HEADER + f"{monday},false,ছুটি,Holiday\n{friday},yes,বিশেষ,Special\n{sunday},true,,\n"
    )
    preview = import_calendar_csv(actor=admin_user, file_id=f.pk, commit=False).as_dict()
    assert preview["errors"] == 0 and preview["committed"] is False
    assert preview["counts"] == {"create": 2, "update": 0, "remove": 0, "unchanged": 1}
    assert [r["action"] for r in preview["rows"]] == ["create", "create", "unchanged"]
    assert WorkingDay.objects.count() == 0  # a preview writes nothing
    done = import_calendar_csv(
        actor=admin_user, file_id=f.pk, commit=True, reason="Gazette holiday list 2027"
    ).as_dict()
    assert done["committed"] is True and WorkingDay.objects.count() == 2
    assert WorkingDay.objects.get(pk=friday).is_working_day is True
    rows = AuditLog.objects.filter(entity="core.working_day")
    assert rows.count() == 2 and {r.after["import_sha256"] for r in rows} == {f.sha256}
    again = import_calendar_csv(actor=admin_user, file_id=f.pk, commit=False).as_dict()
    assert again["counts"]["unchanged"] == 3 and again["counts"]["create"] == 0


def test_one_bad_row_blocks_the_whole_import_and_is_reported(admin_user, csv_file):
    monday = next_weekday(0)
    yesterday = today() - timedelta(days=1)
    lines = [
        f"{monday},false,,Good",
        "not-a-date,false,,",
        f"{monday},false,,Duplicate",
        f"{next_weekday(1)},maybe,,",
        f"{yesterday},false,,Past",
        f"{next_weekday(2)},false,{'x' * 201},",
    ]
    f = csv_file(HEADER + "\n".join(lines) + "\n")
    report = import_calendar_csv(actor=admin_user, file_id=f.pk, commit=False).as_dict()
    errors = {r["line"]: r["errors"] for r in report["rows"] if r["errors"]}
    assert errors == {
        3: ["date_invalid"],
        4: ["date_duplicate"],
        5: ["working_flag_invalid"],
        6: ["date_past"],
        7: ["note_too_long"],
    }
    assert report["rows"][0]["status"] == "ok" and report["errors"] == 5
    with pytest.raises(BusinessRuleError) as e:
        import_calendar_csv(actor=admin_user, file_id=f.pk, commit=True, reason="try")
    assert e.value.code == "CSV_INVALID" and e.value.data["errors"] == 5
    assert WorkingDay.objects.count() == 0  # nothing imported until every line is fixed


def test_unknown_missing_or_reordered_columns_are_refused(admin_user, csv_file):
    for text in (
        "date,is_working_day,note_bn,note_en,extra\n",
        "date,is_working_day,note_en\n",
        "is_working_day,date,note_bn,note_en\n",
        "",
    ):
        with pytest.raises(BusinessRuleError) as e:
            import_calendar_csv(actor=admin_user, file_id=csv_file(text).pk, commit=False)
        assert e.value.code == "CSV_INVALID" and e.value.data["reason"] == "columns"
    with pytest.raises(BusinessRuleError) as e:
        import_calendar_csv(
            actor=admin_user, file_id=csv_file(HEADER, purpose="OTHER").pk, commit=False
        )
    assert e.value.data["reason"] == "not an import file"
    import uuid

    with pytest.raises(BusinessRuleError):
        import_calendar_csv(actor=admin_user, file_id=uuid.uuid4(), commit=False)


def test_update_remove_and_a_commit_that_needs_a_reason(admin_user, super_admin_user, csv_file):
    monday = next_weekday(0)
    friday = next_weekday(4)
    set_working_day(
        actor=admin_user, day=monday, is_working_day=False, reason="holiday", note_en="old"
    )
    set_working_day(actor=admin_user, day=friday, is_working_day=True, reason="special")
    f = csv_file(HEADER + f"{monday},false,,new note\n{friday},false,,\n")
    report = import_calendar_csv(actor=admin_user, file_id=f.pk, commit=False).as_dict()
    assert [r["action"] for r in report["rows"]] == ["update", "remove"]
    with pytest.raises(BusinessRuleError) as e:
        import_calendar_csv(actor=admin_user, file_id=f.pk, commit=True, reason="")
    assert e.value.code == "REASON_REQUIRED"
    import_calendar_csv(actor=admin_user, file_id=f.pk, commit=True, reason="yearly update")
    assert (
        WorkingDay.objects.get(pk=monday).note_en == "new note"
        and not WorkingDay.objects.filter(pk=friday).exists()
    )


def test_a_super_admin_may_import_past_dates(super_admin_user, csv_file):
    past = today() - timedelta(days=30)
    flip = (
        past.weekday() not in calendar.WEEKEND_DAYS
    )  # a holiday on a working day, else a special day
    f = csv_file(HEADER + f"{past},{'false' if flip else 'true'},,\n")
    assert (
        import_calendar_csv(actor=super_admin_user, file_id=f.pk, commit=False).as_dict()["errors"]
        == 0
    )
    import_calendar_csv(actor=super_admin_user, file_id=f.pk, commit=True, reason="Correction")
    assert WorkingDay.objects.filter(pk=past).exists()


def test_accepts_a_byte_order_mark_and_flag_spellings(admin_user, csv_file):
    monday, tuesday = next_weekday(0), next_weekday(1)
    f = csv_file("﻿" + HEADER + f"{monday},FALSE,,\n{tuesday},0,,\n")
    assert (
        import_calendar_csv(actor=admin_user, file_id=f.pk, commit=False).as_dict()["counts"][
            "create"
        ]
        == 2
    )


def test_the_deadline_hook_returns_nothing_until_phase_3():
    from apps.core.calendar_services import affected_deadlines

    assert affected_deadlines(date(2027, 1, 1)) == []
