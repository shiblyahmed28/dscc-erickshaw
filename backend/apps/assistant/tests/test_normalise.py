# ruff: noqa: E501
"""X10.5: the normaliser — digits, case, punctuation, spelling variants, stop words, the language."""

import pytest

from apps.assistant import normalise as n


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("  How MUCH is the FEE?? ", "how much is the fee"),
        ("আবেদন নম্বর ১২৩৪৫", "আবেদন নম্বর 12345"),
        ("ফি কত?‌।", "ফি কত"),
        ("APP-২০২৬-০০০১২৩", "app-2026-000123"),
        ("a‍b", "ab"),
    ],
)
def test_clean_lowers_case_turns_bangla_digits_and_drops_punctuation(text, expected):
    assert n.clean(text) == expected


@pytest.mark.parametrize(
    ("text", "lang", "expected"),
    [
        ("how do I pay", None, "en"),
        ("কীভাবে পরিশোধ করব", None, "bn"),
        ("renewal কীভাবে করব", None, "bn"),
        ("কীভাবে পরিশোধ করব", "en", "en"),  # the user's own choice wins
        ("how do I pay", "bn", "bn"),
        ("how do I pay", "fr", "en"),  # an unknown choice is ignored
    ],
)
def test_the_language_is_the_users_choice_else_the_script(text, lang, expected):
    assert n.detect_language(text, lang) == expected


@pytest.mark.parametrize(
    "variants",
    [
        ("registration", "রেজিস্ট্রেশন", "নিবন্ধন", "registering", "রেজিস্ট্রেশনে", "নিবন্ধনের"),
        ("fee", "fees", "ফি", "খরচ", "cost"),
        ("licence", "license", "লাইসেন্স", "লাইসেন্সের"),
        ("renew", "renewal", "নবায়ন", "নবায়নের"),
        ("number plate", "নম্বর প্লেট", "plate"),
    ],
)
def test_spelling_variants_and_transliterations_become_one_concept(variants):
    forms = {tuple(n.concept_tokens(v)) for v in variants}
    assert len(forms) == 1, forms


def test_stop_words_and_question_words_are_dropped_in_both_languages():
    assert n.concept_tokens("how do I pay the fee") == ["pay", "fee"]
    assert n.concept_tokens("আমার ফি কত") == ["fee"]
    assert n.concept_tokens("আমার") == []  # a stop word is dropped before it is stemmed


def test_a_concept_can_stand_for_several_tokens():
    assert n.concept_tokens("fitness test") == ["fitness", "inspection"]


def test_the_stemmer_cuts_plurals_and_bangla_suffixes_but_not_short_words():
    assert n.stem("documents") == "document"
    assert n.stem("registered") == "register"
    assert n.stem("bus") == "bus"
    assert n.stem("গ্যারেজের") == "গ্যারেজ"
    assert n.stem("বুকে") == "বুক"
    assert n.stem("কে") == "কে"


def test_a_long_digit_run_is_found_even_when_split_by_spaces_or_dashes():
    assert n.has_long_digit_run("my nid is 1234567890")
    assert n.has_long_digit_run("আমার নম্বর ০১৭১১-১২৩৪৫৬")
    assert n.has_long_digit_run("1234 567 890")
    # an application number holds ten digits: it is read as a number to protect, never stored
    assert n.has_long_digit_run("application APP-2026-000123 please")
    assert not n.has_long_digit_run("9 digits 123456789")


def test_numbers_in_a_message_are_read_in_either_script():
    assert n.numbers_in("১২ and 34") == ["12", "34"]
