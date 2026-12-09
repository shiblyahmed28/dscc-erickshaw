# ruff: noqa: E501
"""The rule engine (X10.5, ADR-X102): no AI model. Language detection, normalisation, the question
bank, the data intents, and a confidence threshold below which it says it did not understand."""

import re
from typing import Any

from apps.core import settings_store
from apps.core.permissions import CITIZEN as USER_CITIZEN
from apps.core.permissions import STAFF as USER_STAFF

from . import bank, intents_citizen, intents_officer, matcher
from .normalise import clean, detect_language
from .reply import ANONYMOUS, CITIZEN, OFFICER, Engine, Reply

MAX_CHARS = 300
DEFAULT_MIN_CONFIDENCE = 45
SUGGESTIONS = 3

_GREETING = re.compile(
    r"^(hi|hello|hey|salam|assalamu alaikum|assalamualaikum|good (morning|afternoon|evening)|সালাম|আসসালামু আলাইকুম|আসসালামুয়ালাইকুম|নমস্কার|হ্যালো|হাই|হ্যালো)\b"
)
_THANKS = re.compile(r"^(thanks|thank you|thx|ok thanks|ধন্যবাদ|শুক্রিয়া|থ্যাংকস|থ্যাঙ্ক ইউ)\b")

TEXT = {
    "greeting": (
        "আসসালামু আলাইকুম! আমি সহায়ক। ফি, নিয়ম, কাগজপত্র বা আপনার আবেদনের পরবর্তী করণীয় সম্পর্কে জিজ্ঞাসা করুন।",
        "Hello! I am the help assistant. Ask me about fees, rules, documents, or what to do next on your application.",
    ),
    "thanks": (
        "আপনাকেও ধন্যবাদ। আর কিছু জানার থাকলে জিজ্ঞাসা করুন।",
        "You are welcome. Ask me anything else you need.",
    ),
    "fallback": (
        "দুঃখিত, বুঝতে পারিনি। নিচের প্রশ্নগুলোর একটি চেষ্টা করুন, অথবা সরাসরি যোগাযোগ করুন (হটলাইন {hotline})।",
        "Sorry, I did not understand. Try one of the questions below, or contact the office (hotline {hotline}).",
    ),
    "signin": (
        "এই উত্তরটি আপনার নিজের তথ্য থেকে দেওয়া হয়। সাইন ইন করে আবার জিজ্ঞাসা করুন।",
        "This answer uses your own records. Please sign in and ask again.",
    ),
    "signin_label": ("সাইন ইন", "Sign in"),
    "contact_label": ("যোগাযোগ", "Contact"),
}
# a path under ``/pages/`` is a page of the public homepage (a full page load, not a portal route)
CONTACT_PATH = "/pages/contact.html"
CONTACT_ENTRY = "contact.how"
DEFAULT_QUESTIONS: dict[str, tuple[str, ...]] = {
    ANONYMOUS: ("reg.how", "fee.overview", "contact.how"),
    CITIZEN: ("next.steps", "pay.dues", "fee.overview"),
    OFFICER: ("off.find_vehicle", "off.tasks", "off.verify"),
}


def audience_of(user: Any) -> str:
    if user is None or not getattr(user, "is_authenticated", False):
        return ANONYMOUS
    kind = getattr(user, "user_type", None)
    if kind == USER_CITIZEN:
        return CITIZEN
    if kind == USER_STAFF:
        return OFFICER
    return ANONYMOUS


def min_confidence() -> int:
    try:
        return int(
            settings_store.get_value("ASSISTANT_MIN_CONFIDENCE", default=DEFAULT_MIN_CONFIDENCE)
        )
    except TypeError, ValueError:
        return DEFAULT_MIN_CONFIDENCE


def _allowed(audience: str) -> tuple[str, ...]:
    return {ANONYMOUS: ("all",), CITIZEN: ("all", CITIZEN), OFFICER: ("all", OFFICER)}[audience]


def _text(key: str, lang: str) -> str:
    return TEXT[key][0 if lang == "bn" else 1]


class RuleEngine(Engine):
    def answer(
        self, message: str, user: Any, lang: str | None, context: dict[str, Any] | None
    ) -> Reply:
        text = (message or "").strip()[:MAX_CHARS]
        language = detect_language(text, lang)
        audience = audience_of(user)

        def done(reply: Reply) -> Reply:
            reply.lang, reply.audience = language, audience
            return reply

        normalised = clean(text)
        if not normalised:
            return done(self._fallback(text, language, audience))
        if _THANKS.match(normalised):
            return done(
                Reply(
                    _text("thanks", language),
                    intent="thanks",
                    confidence=100,
                    quick_replies=self._defaults(language, audience),
                )
            )
        if _GREETING.match(normalised) and len(normalised.split()) <= 3:
            return done(
                Reply(
                    _text("greeting", language),
                    intent="greeting",
                    confidence=100,
                    quick_replies=self._defaults(language, audience),
                )
            )

        # an application number or a registration number typed in the message is a lookup
        if audience == CITIZEN and intents_citizen.find_application_no(text):
            reply = intents_citizen.status(user, language, text)
            reply.intent, reply.confidence = "task:citizen.status", 95
            return done(reply)
        if audience == OFFICER and intents_officer.looks_like_vehicle_number(text):
            reply = intents_officer.find_vehicle(user, language, text)
            reply.intent, reply.confidence = "task:officer.find_vehicle", 90
            return done(reply)

        threshold = min_confidence()
        # a visitor's question is ranked against the citizen entries too: "what should I do next"
        # is a question about their own records, not about the public entry that happens to be near
        wanted = _allowed(audience) + (("citizen",) if audience == ANONYMOUS else ())
        ranked = matcher.rank(text, language, audiences=wanted)
        best = ranked[0] if ranked else None
        if (
            best is not None
            and best.score >= threshold
            and audience == ANONYMOUS
            and best.entry.audience == CITIZEN
        ):
            return done(
                Reply(
                    _text("signin", language),
                    intent="signin",
                    confidence=int(best.score),
                    links=[{"label": _text("signin_label", language), "path": "/home"}],
                )
            )
        if best is None or best.score < threshold:
            return done(self._fallback(text, language, audience, ranked))
        return done(self._from_entry(best, user, language, audience, text))

    # --------------------------------------------------------------- pieces
    def _from_entry(
        self, best: matcher.Candidate, user: Any, language: str, audience: str, text: str
    ) -> Reply:
        entry = best.entry
        confidence = round(best.score)
        if entry.task:
            handler = {**intents_citizen.HANDLERS, **intents_officer.HANDLERS}[entry.task]
            reply = handler(user, language, text)
            reply.intent, reply.confidence = f"task:{entry.task}", confidence
        else:
            links = [dict(link) for link in entry.links]
            if audience == OFFICER and entry.audience != OFFICER:
                links = []  # the citizen portal's pages do not exist in the officer portal
            reply = Reply(
                bank.fill(entry.answer, language),
                links=links,
                intent=f"bank:{entry.id}",
                confidence=confidence,
                matched_id=entry.id,
            )
        reply.quick_replies = reply.quick_replies or self._follow_ups(entry, language, audience)
        return reply

    def _questions(
        self, ids: tuple[str, ...] | list[str], language: str, audience: str
    ) -> list[str]:
        known = bank.by_id(language)
        out: list[str] = []
        for entry_id in ids:
            entry = known.get(entry_id)
            if entry and entry.audience in _allowed(audience) and entry.questions:
                out.append(entry.questions[0])
        return out

    def _follow_ups(self, entry: bank.Entry, language: str, audience: str) -> list[str]:
        return self._questions(entry.next, language, audience)[:SUGGESTIONS]

    def _defaults(self, language: str, audience: str) -> list[str]:
        return self._questions(DEFAULT_QUESTIONS[audience], language, audience)

    def _fallback(
        self, text: str, language: str, audience: str, ranked: list[matcher.Candidate] | None = None
    ) -> Reply:
        picks: list[str] = []
        for cand in ranked or []:
            if (
                cand.score >= 20
                and cand.entry.questions
                and cand.entry.audience in _allowed(audience)
            ):
                picks.append(cand.entry.questions[0])
        for question in self._defaults(language, audience):
            if question not in picks:
                picks.append(question)
        links: list[dict[str, str]] = []
        if audience == OFFICER:
            # the homepage's contact page is on the citizen origin and may not be reachable from
            # the officer portal: the officer gets the contact answer as a suggested question
            contact = self._questions([CONTACT_ENTRY], language, audience)
            picks = [q for q in picks if q not in contact][: SUGGESTIONS - 1] + contact
        else:
            links = [{"label": _text("contact_label", language), "path": CONTACT_PATH}]
        return Reply(
            bank.fill(_text("fallback", language), language),
            quick_replies=picks[:SUGGESTIONS],
            links=links,
            intent="fallback",
            confidence=round(ranked[0].score) if ranked else 0,
        )


_ENGINES: dict[str, Engine] = {"rule": RuleEngine()}


def get_engine() -> Engine:
    """The engine named by the setting ``ASSISTANT_ENGINE`` (only ``rule`` exists)."""
    name = str(settings_store.get_value("ASSISTANT_ENGINE", default="rule"))
    return _ENGINES.get(name, _ENGINES["rule"])
