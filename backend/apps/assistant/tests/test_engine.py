# ruff: noqa: RUF001
"""X10.5: the rule engine — language, small talk, audiences, the threshold, the follow-up chips."""

import pytest

from apps.assistant import engine, services
from apps.assistant.models import AssistantLog
from apps.assistant.reply import ANONYMOUS, CITIZEN, OFFICER, Reply
from apps.core import settings_store

from .conftest import api  # noqa: F401

pytestmark = pytest.mark.django_db


def ask(message, user=None, lang=None) -> Reply:
    return engine.engine_for(user).answer(message, user, lang, None)


def test_the_officer_engine_is_chosen_by_the_setting_and_the_citizen_engine_is_rule_based():
    assert isinstance(engine.officer_engine(), engine.OfficerEngine)
    settings_store.save_current("ASSISTANT_ENGINE", "rule", group="system")
    assert isinstance(engine.officer_engine(), engine.OfficerEngine)
    assert isinstance(engine.citizen_engine(), engine.CitizenEngine)


def test_an_answer_in_english_and_in_bangla_is_a_filled_bank_entry():
    en = ask("how much is the registration fee")
    assert en.intent == "bank:fee.reg" and en.lang == "en" and en.audience == ANONYMOUS
    assert "{" not in en.text and en.confidence >= engine.DEFAULT_MIN_CONFIDENCE
    bn = ask("নিবন্ধন ফি কত")
    assert bn.intent == "bank:fee.reg" and bn.lang == "bn"
    assert "৳" not in bn.text and any("০" <= ch <= "৯" for ch in bn.text)  # Bangla digits


def test_the_users_chosen_language_wins_over_the_script_of_the_question():
    reply = ask("নিবন্ধন ফি কত", lang="en")
    assert reply.lang == "en" and reply.intent == "bank:fee.reg"
    assert not any("ঀ" <= ch <= "৿" for ch in reply.text)


def test_a_follow_up_is_a_question_the_user_can_press():
    reply = ask("how do I register my e-rickshaw")
    assert reply.quick_replies and len(reply.quick_replies) <= 3
    for chip in reply.quick_replies:
        assert ask(chip).intent.startswith("bank:"), chip  # each chip leads to an answer


def test_greetings_and_thanks_get_a_greeting_and_the_default_questions():
    hello = ask("hello")
    assert hello.intent == "greeting" and hello.quick_replies
    assert ask("ধন্যবাদ").intent == "thanks"
    assert ask("আসসালামু আলাইকুম").intent == "greeting"


@pytest.mark.parametrize("message", ["", "   ", "???", "asdf qwer zxcv", "আজকের আবহাওয়া কেমন"])
def test_below_the_threshold_it_says_it_did_not_understand_with_three_questions_and_a_hotline(
    message,
):
    settings_store.save_current("CITY_HOTLINE", "16999", group="city")
    reply = ask(message)
    assert reply.intent == "fallback"
    assert len(reply.quick_replies) == 3
    assert "hotline 16999" in reply.text or "হটলাইন ১৬৯৯৯" in reply.text


@pytest.mark.parametrize("lang", ["bn", "en"])
def test_without_a_hotline_no_answer_prints_an_empty_one(lang):
    """X11 I-65: the hotline is optional; "(hotline )" was printed when it was not set."""
    settings_store.save_current("CITY_HOTLINE", "", group="city")
    reply = ask("asdf qwer zxcv", lang=lang)
    assert reply.intent == "fallback"
    assert "hotline" not in reply.text and "হটলাইন" not in reply.text and "()" not in reply.text
    contact = ask("hotline number" if lang == "en" else "হটলাইন নম্বর", lang=lang)
    assert contact.intent == "bank:contact.how"
    assert engine.bank.NOT_PUBLISHED[lang] in contact.text


@pytest.mark.parametrize(("lang", "label"), [("bn", "যোগাযোগ"), ("en", "Contact")])
def test_the_fallback_of_a_visitor_and_a_citizen_has_a_contact_link(make_citizen, lang, label):
    for user in (None, make_citizen()):
        reply = ask("asdf qwer zxcv", user, lang)
        assert reply.intent == "fallback" and len(reply.quick_replies) == 3
        assert reply.links == [{"label": label, "path": engine.CONTACT_PATH}]


def test_the_fallback_of_an_officer_offers_the_contact_answer_as_a_question_not_a_link(person):
    officer = person("officer")
    reply = ask("asdf qwer zxcv", officer, "en")
    assert reply.intent == "fallback" and reply.links == []
    assert len(reply.quick_replies) == 3
    assert reply.quick_replies[-1] == engine.bank.by_id("en")[engine.CONTACT_ENTRY].questions[0]
    # and that question really is answered by the contact entry
    assert ask(reply.quick_replies[-1], officer, "en").intent == "bank:contact.how"


def test_the_threshold_is_a_setting():
    assert ask("how much is the registration fee").intent == "bank:fee.reg"
    settings_store.save_current("ASSISTANT_MIN_CONFIDENCE", 90, group="system")
    assert engine.min_confidence() == 90
    assert ask("how many vehicles can be under one nid").intent == "fallback"  # scores about 58
    settings_store.save_current("ASSISTANT_MIN_CONFIDENCE", 0, group="system")
    assert ask("registration").intent != "fallback"


def test_a_visitor_who_is_not_signed_in_gets_public_answers_and_is_asked_to_sign_in_for_data(
    make_citizen,
):
    assert ask("what should I do next").intent == "signin"
    assert ask("what do I owe").intent == "signin"
    assert ask("how much is the form").intent == "bank:fee.form"
    assert engine.audience_of(None) == ANONYMOUS
    assert engine.audience_of(make_citizen()) == CITIZEN


def test_an_officer_only_question_is_not_answered_to_a_citizen_or_a_visitor(make_citizen):
    question = "how do I verify the documents of an application"
    assert ask(question, make_citizen()).intent == "fallback"
    assert ask(question).intent == "fallback"


def test_an_officer_does_not_get_the_citizen_portals_links(person):
    officer = person("officer")
    reply = ask("how do I register my e-rickshaw", officer)
    assert reply.intent == "bank:reg.how" and reply.links == []
    assert engine.audience_of(officer) == OFFICER
    own = ask("how do I verify the documents of an application", officer)
    assert own.links and own.links[0]["path"] == "/approvals"


def test_the_log_keeps_the_intent_but_the_text_only_when_unanswered_and_free_of_personal_data():
    answered = services.respond(
        audience="citizen", user=None, message="how much is the form", lang=None
    )
    row = AssistantLog.objects.get()
    assert row.intent == answered.intent and row.answered and row.text == ""

    services.respond(audience="citizen", user=None, message="zzz qqq xxx", lang=None)
    unanswered = AssistantLog.objects.get(answered=False)
    assert unanswered.text == "zzz qqq xxx" and unanswered.audience == "anonymous"

    for secret in (
        "zzz 1234567890 qqq",  # a NID
        "zzz 01712345678 qqq",  # a phone number
        "zzz ০১৭১২৩৪৫৬৭৮ qqq",  # in Bangla digits
        "zzz 0171-234 5678 qqq",  # split by dashes and spaces
        "zzz me@example.com qqq",  # an e-mail address
    ):
        services.respond(audience="citizen", user=None, message=secret, lang=None)
    # whatever became of each message (an identifier is refused since X14), only the harmless
    # question's text was kept
    stored = list(AssistantLog.objects.values_list("text", flat=True))
    assert [t for t in stored if t] == ["zzz qqq xxx"]
