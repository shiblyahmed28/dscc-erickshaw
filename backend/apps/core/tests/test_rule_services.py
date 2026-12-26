from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.core import rule_schemas, rules
from apps.core.exceptions import BusinessRuleError
from apps.core.models import AuditLog, RegulatoryRule
from apps.core.rule_services import change_rule, delete_future_rule, edit_future_rule

pytestmark = pytest.mark.django_db
REF = "S.R.O. test/2026"


@pytest.fixture(autouse=True)
def seeded():
    call_command("seed_rules", verbosity=0)


def today():
    return timezone.localdate()


def days(n):
    return today() + timedelta(days=n)


def rows(code):
    return list(RegulatoryRule.objects.filter(code=code).order_by("effective_from"))


# one valid and one invalid value for every seeded rule code
EXAMPLES = {
    "MIN_AGE": (19, 0),
    "MIN_DRIVER_AGE": (20, "x"),
    "MAX_REG_PER_NID": ({"limit": 6, "mode": "BLOCK"}, {"limit": 6, "mode": "STOP"}),
    "REG_VALIDITY_YEARS": (10, -1),
    "ECONOMIC_LIFE_YEARS": (11, 1.5),
    "DECISION_SLA_WD": (20, True),
    "REJECTION_NOTICE_WD": (5, None),
    "APPEAL_WINDOW_WD": (15, "10"),
    "MAX_SPEED_KMH": (20, 0),
    "SLOW_AREA_SPEED_KMH": (10, -5),
    "HORN_MAX_DB": (45, 0),
    "RENEWAL_REMINDER_DAYS": ([90, 30], []),
    "RENEWAL_GRACE_DAYS": (5, -1),
    "OBSERVED_WINDOW_HOURS": (3, 0),
    "ACTIVE_WINDOW_DAYS": (14, 0),
    "INSURANCE_REQUIRED": (True, "yes"),
    "FITNESS_FEE_BEFORE_INSPECTION": (False, 1),
    "REFUND_WINDOW_DAYS_AFTER_PAYMENT": (45, -1),
    "REFUND_REQUIRES_TWO_PEOPLE": (False, "no"),
    "REFUNDABLE_FEE_CODES": (["REG_2P"], [1]),
    "NID_VERIFY_MODE": ("api", "maybe"),
}


def test_examples_cover_every_rule_code():
    assert set(EXAMPLES) == set(rule_schemas.SCHEMAS)


def test_the_fitness_validity_is_a_police_setting_and_not_a_rule(admin_user):
    """The fitness validity has **one** source: the Police master setting (ADR-W-015, X9.1 H.4 (2)).

    The rule-table copy of ``FITNESS_VALIDITY_MONTHS`` was dead — nothing read it, and the
    certificate's validity comes from ``settings_store.get_value`` (compliance/services.py). The
    rule editor used to offer it, so a super administrator could change a copy that had no effect.
    """
    assert "FITNESS_VALIDITY_MONTHS" not in rule_schemas.SCHEMAS
    assert not RegulatoryRule.objects.filter(code="FITNESS_VALIDITY_MONTHS").exists()
    # the rule table refuses the code outright — it is not a rule at all
    with pytest.raises(BusinessRuleError) as e:
        change_rule(
            actor=admin_user,
            code="FITNESS_VALIDITY_MONTHS",
            value=6,
            effective_from=days(30),
            gazette_ref=REF,
            reason="test",
        )
    assert e.value.code == "RULE_UNKNOWN"


@pytest.mark.parametrize("code", sorted(EXAMPLES))
def test_every_rule_accepts_its_valid_value_and_refuses_an_invalid_one(admin_user, code):
    good, bad = EXAMPLES[code]
    with pytest.raises(BusinessRuleError) as e:
        change_rule(
            actor=admin_user,
            code=code,
            value=bad,
            effective_from=days(30),
            gazette_ref=REF,
            reason="test",
        )
    assert e.value.code == "RULE_INVALID"
    assert len(rows(code)) >= 1 and all(
        r.effective_from <= today() for r in rows(code)
    )  # nothing written
    out = change_rule(
        actor=admin_user,
        code=code,
        value=good,
        effective_from=days(30),
        gazette_ref=REF,
        reason="test",
    )
    assert out.rule is not None and out.rule.value == good and out.rule.effective_from == days(30)


def test_unknown_codes_are_refused(admin_user):
    with pytest.raises(BusinessRuleError) as e:
        change_rule(
            actor=admin_user,
            code="NOPE",
            value=1,
            effective_from=days(5),
            gazette_ref=REF,
            reason="x",
        )
    assert e.value.code == "RULE_UNKNOWN"


def test_a_future_change_leaves_today_alone_and_keeps_both_rows(admin_user):
    before = rules.int_("DECISION_SLA_WD")
    out = change_rule(
        actor=admin_user,
        code="DECISION_SLA_WD",
        value=25,
        effective_from=days(30),
        gazette_ref=REF,
        reason="Amendment 7",
    )
    assert rules.int_("DECISION_SLA_WD") == before == 30
    assert (
        rules.int_("DECISION_SLA_WD", on=days(30)) == 25
        and rules.int_("DECISION_SLA_WD", on=days(29)) == 30
    )
    old, new = rows("DECISION_SLA_WD")
    assert (
        old.effective_to == days(30) and new.effective_from == days(30) and new.effective_to is None
    )
    assert (
        new.gazette_ref == REF
        and new.description_en == old.description_en
        and new.created_by == admin_user
    )
    assert out.plan.back_dated is False


def test_the_audit_row_has_before_after_reference_and_reason(admin_user):
    change_rule(
        actor=admin_user,
        code="HORN_MAX_DB",
        value=42,
        effective_from=days(10),
        gazette_ref=REF,
        reason="Environment notice 4",
    )
    row = AuditLog.objects.get(entity="core.rule", action="CONFIG_CHANGE")
    assert row.actor_user == admin_user
    assert row.before["value"] == 40 and row.after["value"] == 42
    assert row.after["gazette_ref"] == REF and row.after["reason"] == "Environment notice 4"
    assert row.after["plan"]["adjusts"][0]["new_effective_to"] == days(10).isoformat()


def test_reference_and_reason_are_required(admin_user):
    for ref, reason, code in (
        ("", "why", "REFERENCE_REQUIRED"),
        ("  ", "why", "REFERENCE_REQUIRED"),
        (REF, "", "REASON_REQUIRED"),
        (REF, "   ", "REASON_REQUIRED"),
    ):
        with pytest.raises(BusinessRuleError) as e:
            change_rule(
                actor=admin_user,
                code="HORN_MAX_DB",
                value=42,
                effective_from=days(10),
                gazette_ref=ref,
                reason=reason,
            )
        assert e.value.code == code


def test_switching_the_nid_limit_mode_from_today_takes_effect_at_once(admin_user):
    assert rules.nid_limit().mode == "WARN"
    change_rule(
        actor=admin_user,
        code="MAX_REG_PER_NID",
        value={"limit": 5, "mode": "BLOCK"},
        effective_from=today(),
        gazette_ref=REF,
        reason="Policy decision",
    )
    assert rules.nid_limit() == (5, "BLOCK")  # cache invalidated, no waiting
    with pytest.raises(
        BusinessRuleError
    ) as e:  # the row that started today cannot be replaced today
        change_rule(
            actor=admin_user,
            code="MAX_REG_PER_NID",
            value={"limit": 5, "mode": "WARN"},
            effective_from=today(),
            gazette_ref=REF,
            reason="Oops",
        )
    assert e.value.code == "VERSION_START_EXISTS"
    change_rule(
        actor=admin_user,
        code="MAX_REG_PER_NID",
        value={"limit": 5, "mode": "WARN"},
        effective_from=days(1),
        gazette_ref=REF,
        reason="Back to warn",
    )
    assert rules.nid_limit().mode == "BLOCK" and rules.nid_limit(days(1)).mode == "WARN"
    assert len(rows("MAX_REG_PER_NID")) == 3  # the seed row and two new versions


def test_back_dating_needs_a_super_admin(admin_user, super_admin_user):
    with pytest.raises(BusinessRuleError) as e:
        change_rule(
            actor=admin_user,
            code="HORN_MAX_DB",
            value=42,
            effective_from=days(-3),
            gazette_ref=REF,
            reason="late",
        )
    assert e.value.code == "VERSION_PAST_LOCKED"
    assert rows("HORN_MAX_DB")[-1].value == 40
    out = change_rule(
        actor=super_admin_user,
        code="HORN_MAX_DB",
        value=42,
        effective_from=days(-3),
        gazette_ref=REF,
        reason="Correction of a wrong entry",
    )
    assert out.plan.back_dated is True and rules.int_("HORN_MAX_DB", on=days(-2)) == 42
    row = AuditLog.objects.filter(entity="core.rule").latest("at")
    assert (
        row.after["plan"]["back_dated"] is True
        and row.after["reason"] == "Correction of a wrong entry"
    )


def test_a_dry_run_reports_the_plan_and_writes_nothing(admin_user):
    before = list(RegulatoryRule.objects.values_list("pk", "effective_to"))
    out = change_rule(
        actor=admin_user,
        code="HORN_MAX_DB",
        value=42,
        effective_from=days(10),
        gazette_ref=REF,
        reason="preview",
        dry_run=True,
    )
    assert out.rule is None and out.plan.effective_from == days(10)
    assert out.plan.as_dict()["open_deadlines"] == []
    assert list(RegulatoryRule.objects.values_list("pk", "effective_to")) == before
    assert AuditLog.objects.filter(entity="core.rule").count() == 0
    with pytest.raises(
        BusinessRuleError
    ):  # a dry run still validates and still refuses back-dating
        change_rule(
            actor=admin_user,
            code="HORN_MAX_DB",
            value=42,
            effective_from=days(-1),
            gazette_ref=REF,
            reason="p",
            dry_run=True,
        )


def test_future_versions_can_be_edited_and_deleted_but_not_the_one_in_effect(admin_user):
    change_rule(
        actor=admin_user,
        code="HORN_MAX_DB",
        value=42,
        effective_from=days(20),
        gazette_ref=REF,
        reason="first",
    )
    current, future = rows("HORN_MAX_DB")
    with pytest.raises(BusinessRuleError) as e:
        edit_future_rule(actor=admin_user, rule=current, value=39, reason="x")
    assert e.value.code == "VERSION_IN_EFFECT"
    out = edit_future_rule(
        actor=admin_user,
        rule=future,
        value=44,
        effective_from=days(25),
        gazette_ref="Amended ref",
        reason="moved",
    )
    assert (
        out.rule.value == 44
        and out.rule.effective_from == days(25)
        and out.rule.gazette_ref == "Amended ref"
    )
    assert rows("HORN_MAX_DB")[0].effective_to == days(25)
    with pytest.raises(BusinessRuleError):
        edit_future_rule(actor=admin_user, rule=future, value=-1, reason="bad")
    delete_future_rule(actor=admin_user, rule=future, reason="withdrawn")
    only = rows("HORN_MAX_DB")
    assert (
        len(only) == 1
        and only[0].effective_to is None
        and rules.int_("HORN_MAX_DB", on=days(60)) == 40
    )
    gone = AuditLog.objects.filter(entity="core.rule").latest("at")
    assert (
        gone.after["deleted"] is True
        and gone.after["reason"] == "withdrawn"
        and gone.before["value"] == 44
    )
    with pytest.raises(BusinessRuleError):
        delete_future_rule(actor=admin_user, rule=only[0], reason="no")


def test_the_new_version_copies_the_description(admin_user):
    RegulatoryRule.objects.filter(code="HORN_MAX_DB").update(
        description_bn="হর্ন", description_en="Horn limit"
    )
    out = change_rule(
        actor=admin_user,
        code="HORN_MAX_DB",
        value=42,
        effective_from=days(3),
        gazette_ref=REF,
        reason="r",
    )
    assert out.rule.description_en == "Horn limit" and out.rule.description_bn == "হর্ন"


def test_the_seed_run_again_keeps_what_an_administrator_changed(django_user_model):
    """B-161: the seed is part of every upgrade; it stopped on the overlap of the two versions."""
    admin = django_user_model.objects.create_superuser("root@dscc.local", "pw-12345-test")
    change_rule(
        actor=admin,
        code="HORN_MAX_DB",
        value=45,
        effective_from=today(),
        gazette_ref=REF,
        reason="new order",
    )
    before = [(r.value, r.effective_from, r.effective_to) for r in rows("HORN_MAX_DB")]
    assert len(before) == 2
    call_command("seed_rules", verbosity=0)
    assert [(r.value, r.effective_from, r.effective_to) for r in rows("HORN_MAX_DB")] == before
