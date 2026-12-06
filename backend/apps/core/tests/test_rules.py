from datetime import date

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.db import IntegrityError, transaction

from apps.core import rules
from apps.core.exceptions import BusinessRuleError
from apps.core.models import RegulatoryRule
from apps.core.rule_schemas import SCHEMAS
from apps.iam.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture
def seeded():
    call_command("seed_rules")


def _rule(code="MIN_AGE", value=18, start=date(2026, 1, 1), end=None, **kw):
    return RegulatoryRule.objects.create(
        code=code, value=value, effective_from=start, effective_to=end, **kw
    )


def test_seed_loads_every_code_with_two_validity_versions(seeded):
    codes = set(RegulatoryRule.objects.values_list("code", flat=True))
    assert codes == set(SCHEMAS)  # every code has a schema and a seed row
    versions = RegulatoryRule.objects.filter(code="REG_VALIDITY_YEARS").order_by("effective_from")
    assert [(v.value, v.effective_from, v.effective_to) for v in versions] == [
        (5, date(2026, 10, 29), date(2026, 11, 1)),
        (12, date(2026, 11, 1), None),
    ]


def test_seed_is_idempotent_and_restores_edited_values(seeded):
    before = RegulatoryRule.objects.count()
    call_command("seed_rules")
    assert RegulatoryRule.objects.count() == before
    RegulatoryRule.objects.filter(code="HORN_MAX_DB").update(value=99)
    call_command("seed_rules")
    assert rules.int_("HORN_MAX_DB", on=date(2026, 12, 1)) == 40


def test_effective_date_selection(seeded):
    assert rules.get("REG_VALIDITY_YEARS", on=date(2026, 10, 30)) == 5
    assert rules.get("REG_VALIDITY_YEARS", on=date(2026, 10, 31)) == 5
    assert rules.get("REG_VALIDITY_YEARS", on=date(2026, 11, 1)) == 12  # upper bound is exclusive
    assert rules.get("REG_VALIDITY_YEARS", on=date(2030, 1, 1)) == 12  # open-ended


def test_default_date_is_today(seeded, monkeypatch):
    monkeypatch.setattr("apps.core.rules.timezone.localdate", lambda: date(2026, 10, 30))
    assert rules.get("REG_VALIDITY_YEARS") == 5


def test_no_rule_effective_raises(seeded):
    with pytest.raises(ImproperlyConfigured, match="REG_VALIDITY_YEARS"):
        rules.get("REG_VALIDITY_YEARS", on=date(2026, 10, 1))  # before the Gazette
    with pytest.raises(ImproperlyConfigured):
        rules.get("NOT_A_RULE", on=date(2026, 12, 1))


def test_typed_helpers(seeded):
    on = date(2026, 12, 1)
    assert rules.int_("MIN_AGE", on) == 18
    assert rules.bool_("INSURANCE_REQUIRED", on) is False
    assert rules.nid_limit(on) == (5, "WARN")
    assert rules.nid_limit(on).limit == 5
    with pytest.raises(ImproperlyConfigured):
        rules.int_("INSURANCE_REQUIRED", on)  # a boolean is not an int
    with pytest.raises(ImproperlyConfigured):
        rules.bool_("MIN_AGE", on)


def test_database_rejects_overlapping_versions():
    _rule(start=date(2026, 1, 1), end=date(2026, 6, 1))
    with pytest.raises(IntegrityError), transaction.atomic():
        _rule(start=date(2026, 5, 1), end=None)  # overlaps 1 May - 1 Jun
    _rule(start=date(2026, 6, 1), end=None)  # touching bounds are fine ([) period)


def test_period_must_be_ordered():
    with pytest.raises(IntegrityError), transaction.atomic():
        _rule(start=date(2026, 6, 1), end=date(2026, 6, 1))


@pytest.mark.parametrize(
    ("code", "value"),
    [
        ("MIN_AGE", "18"),
        ("MIN_AGE", 0),
        ("MIN_AGE", True),  # booleans are not numbers
        ("MAX_REG_PER_NID", {"limit": 5}),
        ("MAX_REG_PER_NID", {"limit": 5, "mode": "MAYBE"}),
        ("MAX_REG_PER_NID", {"limit": 5, "mode": "WARN", "extra": 1}),
        ("INSURANCE_REQUIRED", 1),
        ("RENEWAL_REMINDER_DAYS", []),
        ("NID_VERIFY_MODE", "sometimes"),
    ],
)
def test_schema_rejects_bad_values(code, value):
    with pytest.raises(BusinessRuleError) as exc:
        _rule(code=code, value=value)
    assert exc.value.code == "RULE_INVALID"
    assert not RegulatoryRule.objects.exists()


def test_unknown_code_is_rejected():
    with pytest.raises(BusinessRuleError) as exc:
        _rule(code="MADE_UP_FEE", value=100)
    assert exc.value.code == "RULE_UNKNOWN"
    assert exc.value.message_bn and exc.value.message_en


def test_cache_is_invalidated_on_save_and_delete():
    rule = _rule(value=18)
    assert rules.int_("MIN_AGE", date(2026, 7, 1)) == 18  # warms the cache
    rule.value = 21
    rule.save()
    assert rules.int_("MIN_AGE", date(2026, 7, 1)) == 21
    rule.delete()
    with pytest.raises(ImproperlyConfigured):
        rules.get("MIN_AGE", date(2026, 7, 1))


def test_lookups_are_cached_between_calls(django_assert_num_queries):
    _rule(value=18)
    rules.get("MIN_AGE", date(2026, 7, 1))
    with django_assert_num_queries(0):
        assert rules.get("MIN_AGE", date(2026, 7, 1)) == 18


def test_stamp_records_creator_once_and_updater_always():
    alice = User.objects.create_user("alice@example.com", "pw-12345-test")
    bob = User.objects.create_user("bob@example.com", "pw-12345-test")
    rule = RegulatoryRule(code="MIN_AGE", value=18, effective_from=date(2026, 1, 1))
    rule.stamp(alice)
    rule.save()
    rule.stamp(bob)
    rule.save()
    rule.refresh_from_db()
    assert rule.created_by == alice and rule.updated_by == bob
    rule.stamp(None)  # no actor: nothing changes
    assert rule.updated_by == bob
    assert str(rule) == "MIN_AGE [2026-01-01 → …)"


def test_seed_all_runs_rules_and_calendar_and_is_a_noop_the_second_time(capsys):
    from apps.core.models import WorkingDay

    call_command("seed_all")
    first = (RegulatoryRule.objects.count(), WorkingDay.objects.count())
    # 22 rules: X9.1 H.4 (2) retired FITNESS_VALIDITY_MONTHS from the rule table — the fitness
    # validity is a Police setting, not a rule (ADR-X71).
    assert first[0] == 22 and first[1] >= 1
    out = capsys.readouterr().out
    assert "seed_rules: 22 created" in out and "seed_all: done" in out
    call_command("seed_all")
    assert (RegulatoryRule.objects.count(), WorkingDay.objects.count()) == first
    assert "seed_rules: 0 created, 0 updated" in capsys.readouterr().out
