from datetime import date

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.core import calendar as cal
from apps.core.models import WorkingDay

pytestmark = pytest.mark.django_db

THU = date(2026, 11, 5)  # Thursday


def test_the_fixture_dates_are_what_the_tests_assume():
    assert THU.weekday() == 3 and date(2026, 11, 6).weekday() == 4  # Fri
    assert date(2026, 11, 7).weekday() == 5 and date(2026, 11, 8).weekday() == 6  # Sat, Sun


def test_weekend_is_friday_and_saturday():
    assert cal.is_working_day(date(2026, 11, 5)) is True  # Thu
    assert cal.is_working_day(date(2026, 11, 6)) is False  # Fri
    assert cal.is_working_day(date(2026, 11, 7)) is False  # Sat
    assert cal.is_working_day(date(2026, 11, 8)) is True  # Sun


def test_add_working_days_skips_friday_and_saturday():
    assert cal.add_working_days(THU, 1) == date(2026, 11, 8)  # Thu + 1 = Sun
    assert cal.add_working_days(THU, 5) == date(2026, 11, 12)  # Sun..Thu
    assert cal.add_working_days(date(2026, 11, 6), 1) == date(2026, 11, 8)  # from a Friday


def test_holiday_is_skipped():
    WorkingDay.objects.create(date=date(2026, 11, 8), is_working_day=False, note_en="Holiday")
    assert cal.is_working_day(date(2026, 11, 8)) is False
    assert cal.add_working_days(THU, 1) == date(2026, 11, 9)


def test_working_override_on_a_saturday_is_honoured():
    WorkingDay.objects.create(date=date(2026, 11, 7), is_working_day=True, note_en="Make-up day")
    assert cal.is_working_day(date(2026, 11, 7)) is True
    assert cal.add_working_days(THU, 1) == date(2026, 11, 7)  # Fri skipped, Sat counts


def test_zero_days_returns_start_if_working_else_next_working_day():
    assert cal.add_working_days(THU, 0) == THU
    assert cal.add_working_days(date(2026, 11, 6), 0) == date(2026, 11, 8)  # Fri -> Sun
    assert cal.add_working_days(date(2026, 11, 7), 0) == date(2026, 11, 8)  # Sat -> Sun


def test_negative_days_are_refused():
    with pytest.raises(ValueError):
        cal.add_working_days(THU, -1)


def test_across_month_and_year_boundary():
    # Thu 31 Dec 2026 + 1 -> Sun 3 Jan 2027 (Fri 1 and Sat 2 skipped)
    assert cal.add_working_days(date(2026, 12, 31), 1) == date(2027, 1, 3)
    # holidays in the next year are read from that year's rows
    WorkingDay.objects.create(date=date(2027, 1, 3), is_working_day=False)
    assert cal.add_working_days(date(2026, 12, 31), 1) == date(2027, 1, 4)
    # month boundary: Thu 30 Apr 2026 + 2 working days = Mon 4 May (Sun 3 May is day 1)
    assert cal.add_working_days(date(2026, 4, 30), 2) == date(2026, 5, 4)


def test_thirty_working_days_matches_manual_count():
    # 30 working days = 6 whole Sun-Thu weeks: Thu 5 Nov + 30 -> Thu 17 Dec 2026
    assert cal.add_working_days(THU, 30) == date(2026, 12, 17)


def test_working_days_between_matches_add_working_days():
    for n in (0, 1, 4, 5, 7, 30):
        assert cal.working_days_between(THU, cal.add_working_days(THU, n)) == n
    assert cal.working_days_between(THU, THU) == 0
    assert cal.working_days_between(THU, date(2026, 11, 7)) == 0  # only Fri, Sat in between
    assert cal.working_days_between(date(2026, 11, 8), THU) == -1  # reversed: negative


def test_next_working_day_is_strictly_after():
    assert cal.next_working_day(THU) == date(2026, 11, 8)
    assert cal.next_working_day(date(2026, 11, 8)) == date(2026, 11, 9)


def test_exceptions_are_cached_per_year_and_invalidated_on_change(django_assert_num_queries):
    cal.is_working_day(THU)
    with django_assert_num_queries(0):
        cal.is_working_day(THU)  # served from the cache
    WorkingDay.objects.create(date=THU, is_working_day=False, note_en="New holiday")
    assert cal.is_working_day(THU) is False  # cache version was bumped by the save
    WorkingDay.objects.get(date=THU).delete()
    assert cal.is_working_day(THU) is True


def test_scan_stops_if_every_day_is_off(monkeypatch):
    monkeypatch.setattr(cal, "is_working_day", lambda d: False)
    with pytest.raises(RuntimeError):
        cal.next_working_day(THU)


def test_seed_calendar_loads_verify_flagged_holidays_and_is_idempotent(capsys):
    call_command("seed_calendar", year=2026)
    assert WorkingDay.objects.count() == 6
    mar26 = WorkingDay.objects.get(date=date(2026, 3, 26))
    assert mar26.is_working_day is False and "[to verify]" in mar26.note_en
    assert "[যাচাই করুন]" in mar26.note_bn
    assert "Needs human verification" in capsys.readouterr().out
    call_command("seed_calendar", year=2026)
    assert WorkingDay.objects.count() == 6
    assert (
        "0 created, 0 updated" in capsys.readouterr().out
    )  # an unchanged re-run reports no change
    WorkingDay.objects.filter(date=date(2026, 3, 26)).update(note_en="edited by hand")
    call_command("seed_calendar", year=2026)
    assert "0 created, 1 updated" in capsys.readouterr().out
    assert "[to verify]" in WorkingDay.objects.get(date=date(2026, 3, 26)).note_en


def test_seed_calendar_without_a_file_does_nothing(capsys):
    call_command("seed_calendar", year=2031)
    assert WorkingDay.objects.count() == 0
    assert "nothing loaded" in capsys.readouterr().out


def test_seed_calendar_rejects_wrong_year_and_bad_files(tmp_path):
    bad_year = tmp_path / "h.json"
    bad_year.write_text('{"entries": [{"date": "2025-01-01"}]}', encoding="utf-8")
    with pytest.raises(CommandError, match="not in 2026"):
        call_command("seed_calendar", year=2026, file=bad_year)
    broken = tmp_path / "b.json"
    broken.write_text("{nope", encoding="utf-8")
    with pytest.raises(CommandError):
        call_command("seed_calendar", year=2026, file=broken)


def test_seed_calendar_special_working_day_entry(tmp_path):
    f = tmp_path / "w.json"
    f.write_text('{"entries": [{"date": "2026-11-07", "is_working_day": true}]}', encoding="utf-8")
    call_command("seed_calendar", year=2026, file=f)
    assert cal.is_working_day(date(2026, 11, 7)) is True
