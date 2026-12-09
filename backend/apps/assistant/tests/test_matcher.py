"""X10.5: the matcher reaches the right answer for at least 90 % of 50+ sample questions per
language, keeps off-topic questions below the threshold and survives a typing mistake."""

import json
from pathlib import Path

import pytest

from apps.assistant import matcher
from apps.assistant.engine import DEFAULT_MIN_CONFIDENCE

DATA = Path(__file__).parent / "data"
ALL = ("all", "citizen", "officer")
ACCURACY = 0.9


def _samples(lang: str) -> list[dict[str, str]]:
    return json.loads((DATA / f"samples_{lang}.json").read_text("utf-8"))


@pytest.mark.parametrize("lang", ["bn", "en"])
def test_at_least_ninety_percent_of_the_sample_questions_reach_the_right_answer(lang):
    rows = _samples(lang)
    assert len(rows) >= 50
    wrong = []
    for row in rows:
        ranked = matcher.rank(row["q"], lang, audiences=ALL)
        top = ranked[0] if ranked else None
        if top is None or top.entry.id != row["id"]:
            wrong.append((row["q"], row["id"], top.entry.id if top else None))
    right = len(rows) - len(wrong)
    assert right / len(rows) >= ACCURACY, f"{right}/{len(rows)}; wrong: {wrong}"


@pytest.mark.parametrize("lang", ["bn", "en"])
def test_every_right_answer_is_above_the_confidence_threshold(lang):
    """A right match under the threshold would be thrown away as "did not understand"."""
    for row in _samples(lang):
        ranked = matcher.rank(row["q"], lang, audiences=ALL)
        if ranked and ranked[0].entry.id == row["id"]:
            assert ranked[0].score >= DEFAULT_MIN_CONFIDENCE, (row["q"], ranked[0].score)


@pytest.mark.parametrize(
    ("lang", "question"),
    [
        ("en", "what is the weather today"),
        ("en", "who won the cricket match"),
        ("en", "bitcoin price"),
        ("en", "tell me a joke"),
        ("en", "how do I fly to london"),
        ("bn", "আজকের আবহাওয়া কেমন"),
        ("bn", "ক্রিকেট ম্যাচ কে জিতেছে"),
        ("bn", "লন্ডনে কীভাবে যাব"),
        ("bn", "একটি গল্প বলুন"),
    ],
)
def test_off_topic_questions_stay_below_the_threshold(lang, question):
    ranked = matcher.rank(question, lang, audiences=ALL)
    assert not ranked or ranked[0].score < DEFAULT_MIN_CONFIDENCE, ranked[0]


def test_a_spelling_mistake_is_read_as_the_word_the_bank_knows():
    top = matcher.rank("registraton fee for rickshaw", "en", audiences=ALL)[0]
    assert top.entry.id == "fee.reg" and top.score >= DEFAULT_MIN_CONFIDENCE


def test_capital_letters_and_question_marks_change_nothing():
    a = matcher.rank("REGISTRATION FEE???", "en", audiences=ALL)[0]
    b = matcher.rank("registration fee", "en", audiences=ALL)[0]
    assert a.entry.id == b.entry.id == "fee.reg"


def test_an_entry_of_another_audience_is_never_ranked():
    ranked = matcher.rank("find a vehicle by registration number", "en", audiences=("all",))
    assert all(c.entry.audience == "all" for c in ranked)
    assert "off.find_vehicle" not in {c.entry.id for c in ranked}


def test_an_empty_question_ranks_nothing():
    assert matcher.rank("", "en") == [] and matcher.rank("???", "bn") == []
