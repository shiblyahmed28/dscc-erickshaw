# ruff: noqa: E501, RUF001
"""X10.5: the question bank — the same entries in both languages, every reference resolves, every
placeholder is filled from the fee table, the rules and the settings, and no number is typed."""

import re

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.assistant import bank
from apps.assistant.normalise import concept_tokens
from apps.core import rules

pytestmark = pytest.mark.django_db

MIN_ENTRIES = 120


@pytest.fixture(autouse=True)
def _masters(db):
    call_command("seed_rules", verbosity=0)
    call_command("seed_fees", verbosity=0)
    call_command("seed_settings", verbosity=0)
    call_command("seed_calendar", year=timezone.localdate().year, verbosity=0)


def test_each_language_holds_at_least_120_entries_with_the_same_ids():
    bn, en = bank.load("bn"), bank.load("en")
    assert len(bn) >= MIN_ENTRIES and len(en) >= MIN_ENTRIES
    assert [e.id for e in bn] == [e.id for e in en]
    assert len({e.id for e in en}) == len(en)


def test_the_bank_covers_every_group_the_prompt_names():
    groups = {e.group for e in bank.load("en")}
    assert {
        "registration", "fees", "documents", "fitness", "renewal", "services", "driving",
        "garage", "manufacturer", "cases", "payments", "account", "contact", "status", "officer",
    } <= groups  # fmt: skip


@pytest.mark.parametrize("lang", ["bn", "en"])
def test_every_entry_is_well_formed(lang):
    known = bank.by_id(lang)
    for e in bank.load(lang):
        assert e.audience in bank.AUDIENCES, e.id
        assert e.questions and all(q.strip() for q in e.questions), e.id
        assert e.answer.strip() or e.task, f"{e.id} has neither an answer nor a task"
        assert set(e.next) <= set(known), f"{e.id}: unknown follow-up"
        for link in e.links:
            assert link["label"] and link["path"].startswith("/"), e.id
        for q in e.questions:
            assert concept_tokens(q), f"{e.id}: '{q}' has nothing left after normalising"
    bn, en = bank.by_id("bn"), bank.by_id("en")
    for entry_id in bn:
        assert bn[entry_id].audience == en[entry_id].audience
        assert bn[entry_id].task == en[entry_id].task
        assert bn[entry_id].next == en[entry_id].next


def test_a_task_entry_names_a_handler_that_exists():
    from apps.assistant import intents_citizen, intents_officer

    handlers = {**intents_citizen.HANDLERS, **intents_officer.HANDLERS}
    for e in bank.load("en"):
        if e.task:
            assert e.task in handlers, e.id
    audiences = {e.audience for e in bank.load("en") if e.task}
    assert audiences == {"citizen", "officer"}


@pytest.mark.parametrize("lang", ["bn", "en"])
def test_no_answer_types_a_fee_or_a_limit_it_uses_a_placeholder(lang):
    """Hard rules 1 and 21: an amount, a limit or a validity is read from the tables. A number in
    an answer is allowed only as a Bangla or English legal citation or an example."""
    allowed = {"384", "392", "2026", "২০২৬", "৩৮৪", "৩৯২", "000001", "000123", "০০০১২৩", "০০০০০১", "6.3", "৬.৩", "21", "২১", "10", "১০", "13", "১৩", "17", "১৭"}  # fmt: skip
    for e in bank.load(lang):
        # a "§21.3" is a pointer to a section of MANUALS.md, not a value
        stripped = re.sub(r"§\s*[0-9০-৯][0-9০-৯.]*", "", bank._PLACEHOLDER.sub("", e.answer))
        for number in re.findall(r"[0-9০-৯][0-9০-৯.,]*", stripped):
            number = number.rstrip(".,")
            # 2 and 4 are the "2 passengers / 4 passengers" bands of the fee table's own wording,
            # and 1, 2, 3 are step counts or "once"; a money amount has at least three digits
            if len(number) < 3 or number in allowed:
                continue
            pytest.fail(f"{e.id} ({lang}) types the number {number!r}")


@pytest.mark.parametrize("lang", ["bn", "en"])
def test_every_placeholder_is_filled_on_a_seeded_system(lang):
    for e in bank.load(lang):
        filled = bank.fill(e.answer, lang)
        assert "{" not in filled and "}" not in filled, f"{e.id}: {filled}"
        assert bank.UNKNOWN[lang] not in filled, f"{e.id} has a placeholder that cannot be read"


def test_the_fee_placeholders_follow_the_fee_table_and_use_bangla_digits_in_bangla():
    from apps.finance import fees

    amount = int(fees.get_fee("REG_4P").amount)
    assert bank.fill("{fee:REG_4P}", "en") == f"{amount:,}"
    assert bank.fill("{fee:REG_4P}", "bn") == f"{amount:,}".translate(
        str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
    )


def test_the_limit_and_validity_placeholders_follow_the_rules():
    assert bank.fill("{nid_limit}", "en") == str(rules.nid_limit().limit)
    assert bank.fill("{rule:REG_VALIDITY_YEARS}", "en") == str(rules.int_("REG_VALIDITY_YEARS"))
    assert bank.fill("{rule:RENEWAL_REMINDER_DAYS}", "en") == "60, 30, 7"


def test_a_value_that_cannot_be_read_becomes_a_neutral_phrase_never_a_typed_number():
    assert bank.fill("{fee:NO_SUCH_FEE}", "en") == bank.UNKNOWN["en"]
    assert bank.fill("{rule:NO_SUCH_RULE}", "bn") == bank.UNKNOWN["bn"]
    assert bank.fill("no placeholder", "en") == "no placeholder"


def test_the_answers_change_when_the_fee_table_changes():
    from apps.finance.models import FeeType

    row = FeeType.objects.filter(code="FORM", effective_to__isnull=True).first()
    assert row is not None
    row.amount = 777
    row.save()
    assert "777" in bank.fill("{fee:FORM}", "en")


def test_the_city_words_come_from_the_settings():
    from apps.core import settings_store
    from apps.core.models import Setting  # noqa: F401  (the table the store reads)

    assert bank.fill("{city}", "en") == "DSCC"
    assert bank.fill("{city_name}", "en").startswith("Dhaka South")
    assert "{" not in bank.fill("{hotline} {address} {website}", "bn")
    assert settings_store.get_value("CITY_CODE") == "DSCC"
