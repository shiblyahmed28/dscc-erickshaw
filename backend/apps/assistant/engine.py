# ruff: noqa: E501
"""The rule engines (X10.5, split in X14, ADR-X103): no AI model. One engine answers citizens and
visitors, another officers. Each has its own audience of bank entries and its own tools (data
intents); they share only how a question is matched to the bank.

The citizen engine never takes an identifier from the message to find data: its tools read the
signed-in citizen's own records, and a message that points at anything else gets one neutral
sentence, the same whether that record exists or not (hard rule 19)."""

import re
from typing import Any

from apps.core import city, settings_store
from apps.core.permissions import CITIZEN as USER_CITIZEN
from apps.core.permissions import STAFF as USER_STAFF

from . import bank, guard, identifiers, intents_citizen, intents_officer, matcher
from .normalise import clean, detect_language
from .reply import ANONYMOUS, CITIZEN, OFFICER, Engine, Reply, Tools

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
    "officer_greeting": (
        "আসসালামু আলাইকুম! আমি কর্মকর্তা সহকারী। কাজের নিয়ম জিজ্ঞাসা করুন, অথবা নিবন্ধন, চেসিস, মোবাইল, এনআইডি বা আবেদন নম্বর লিখে খুঁজুন।",
        "Hello! I am the officer assistant. Ask how a task is done, or type a registration, chassis, mobile, NID or application number to look it up.",
    ),
    "thanks": (
        "আপনাকেও ধন্যবাদ। আর কিছু জানার থাকলে জিজ্ঞাসা করুন।",
        "You are welcome. Ask me anything else you need.",
    ),
    "fallback": (
        "দুঃখিত, বুঝতে পারিনি। নিচের প্রশ্নগুলোর একটি চেষ্টা করুন, অথবা সরাসরি যোগাযোগ করুন (হটলাইন {hotline})।",
        "Sorry, I did not understand. Try one of the questions below, or contact the office (hotline {hotline}).",
    ),
    "fallback_no_hotline": (
        "দুঃখিত, বুঝতে পারিনি। নিচের প্রশ্নগুলোর একটি চেষ্টা করুন, অথবা সরাসরি যোগাযোগ করুন।",
        "Sorry, I did not understand. Try one of the questions below, or contact the office.",
    ),
    "signin": (
        "এই উত্তরটি আপনার নিজের তথ্য থেকে দেওয়া হয়। সাইন ইন করে আবার জিজ্ঞাসা করুন।",
        "This answer uses your own records. Please sign in and ask again.",
    ),
    "refused": (
        "আপনার নিজের আবেদন ছাড়া অন্য কারও তথ্য দেওয়া যায় না।",
        "I can only give information about your own applications, never anyone else's.",
    ),
    "signin_label": ("সাইন ইন", "Sign in"),
    "contact_label": ("যোগাযোগ", "Contact"),
}
# a path under ``/pages/`` is a page of the public homepage (a full page load, not a portal route)
CONTACT_PATH = "/pages/contact.html"
CONTACT_ENTRY = "contact.how"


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


def _text(key: str, lang: str) -> str:
    return TEXT[key][0 if lang == "bn" else 1]


class RuleEngine(Engine):
    """The shared part: small talk, the bank match and its threshold. A subclass says who it
    serves, which tools it has and what it does with a message before the bank is searched."""

    tools: Tools = {}
    greeting = "greeting"

    # --------------------------------------------------------------- per engine
    def audience(self, user: Any) -> str:
        raise NotImplementedError

    def entry_audiences(self, audience: str) -> tuple[str, ...]:
        raise NotImplementedError

    def default_ids(self, audience: str) -> tuple[str, ...]:
        raise NotImplementedError

    def before_bank(
        self, text: str, user: Any, language: str, audience: str, tools: Tools
    ) -> Reply | None:
        return None

    def no_match(
        self,
        text: str,
        user: Any,
        language: str,
        audience: str,
        ranked: list[matcher.Candidate],
    ) -> Reply:
        return self._fallback(language, audience, ranked)

    def ranked_audiences(self, audience: str) -> tuple[str, ...]:
        return self.entry_audiences(audience)

    # --------------------------------------------------------------- the engine
    def answer(
        self,
        message: str,
        user: Any,
        lang: str | None,
        context: dict[str, Any] | None = None,
        tools: Tools | None = None,
    ) -> Reply:
        text = (message or "").strip()[:MAX_CHARS]
        language = detect_language(text, lang)
        audience = self.audience(user)
        reply = self._reply(text, user, language, audience, self.tools if tools is None else tools)
        reply.lang, reply.audience = language, audience
        return reply

    def _reply(self, text: str, user: Any, language: str, audience: str, tools: Tools) -> Reply:
        normalised = clean(text)
        if not normalised:
            return self._fallback(language, audience)
        if _THANKS.match(normalised):
            return self._small_talk("thanks", "thanks", language, audience)
        if _GREETING.match(normalised) and len(normalised.split()) <= 3:
            return self._small_talk("greeting", self.greeting, language, audience)
        reply = self.before_bank(text, user, language, audience, tools)
        if reply is not None:
            return reply
        ranked = matcher.rank(text, language, audiences=self.ranked_audiences(audience))
        best = ranked[0] if ranked else None
        if best is None or best.score < min_confidence():
            return self.no_match(text, user, language, audience, ranked)
        return self._from_entry(best, user, language, audience, text, tools)

    # --------------------------------------------------------------- pieces
    def _small_talk(self, intent: str, key: str, language: str, audience: str) -> Reply:
        return Reply(
            _text(key, language),
            intent=intent,
            confidence=100,
            quick_replies=self._defaults(language, audience),
        )

    def _from_entry(
        self,
        best: matcher.Candidate,
        user: Any,
        language: str,
        audience: str,
        text: str,
        tools: Tools,
    ) -> Reply:
        entry = best.entry
        confidence = round(best.score)
        if entry.task:
            reply = tools[entry.task](user, language, text)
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
            if entry and entry.audience in self.entry_audiences(audience) and entry.questions:
                out.append(entry.questions[0])
        return out

    def _follow_ups(self, entry: bank.Entry, language: str, audience: str) -> list[str]:
        return self._questions(entry.next, language, audience)[:SUGGESTIONS]

    def _defaults(self, language: str, audience: str) -> list[str]:
        return self._questions(self.default_ids(audience), language, audience)

    def _picks(
        self, language: str, audience: str, ranked: list[matcher.Candidate] | None
    ) -> list[str]:
        picks: list[str] = []
        for cand in ranked or []:
            if (
                cand.score >= 20
                and cand.entry.questions
                and cand.entry.audience in self.entry_audiences(audience)
            ):
                picks.append(cand.entry.questions[0])
        for question in self._defaults(language, audience):
            if question not in picks:
                picks.append(question)
        return picks

    def _fallback(
        self, language: str, audience: str, ranked: list[matcher.Candidate] | None = None
    ) -> Reply:
        # I-65: the hotline is optional (CITY_HOTLINE); without one the sentence leaves it out
        key = "fallback" if city.get_city().hotline else "fallback_no_hotline"
        return Reply(
            bank.fill(_text(key, language), language),
            quick_replies=self._picks(language, audience, ranked)[:SUGGESTIONS],
            links=[{"label": _text("contact_label", language), "path": CONTACT_PATH}],
            intent="fallback",
            confidence=round(ranked[0].score) if ranked else 0,
        )


class CitizenEngine(RuleEngine):
    """Visitors (public questions only) and signed-in citizens (also their own records)."""

    tools = intents_citizen.HANDLERS

    def audience(self, user: Any) -> str:
        return CITIZEN if audience_of(user) == CITIZEN else ANONYMOUS

    def entry_audiences(self, audience: str) -> tuple[str, ...]:
        return ("all", CITIZEN) if audience == CITIZEN else ("all",)

    def ranked_audiences(self, audience: str) -> tuple[str, ...]:
        # a visitor's question is ranked against the citizen entries too: "what should I do next"
        # is a question about their own records, not about the public entry that happens to be near
        return ("all", CITIZEN)

    def default_ids(self, audience: str) -> tuple[str, ...]:
        if audience == CITIZEN:
            return ("next.steps", "pay.dues", "fee.overview")
        return ("reg.how", "fee.overview", "contact.how")

    def _refused(self, language: str, audience: str) -> Reply:
        links = []
        if audience == ANONYMOUS:
            links = [{"label": _text("signin_label", language), "path": "/home"}]
        return Reply(
            _text("refused", language),
            quick_replies=self._defaults(language, audience),
            links=links,
            intent="refused",
            confidence=100,
        )

    def before_bank(
        self, text: str, user: Any, language: str, audience: str, tools: Tools
    ) -> Reply | None:
        if guard.asks_for_a_list(text) or guard.asks_about_somebody_else(text):
            return self._refused(language, audience)
        found = identifiers.find(text)
        if not found:
            return None
        # only the caller's own records are read to decide: a number that is not theirs is
        # refused in the same words and the same time whether somebody holds it or not
        if audience != CITIZEN or not guard.all_own(found, user):
            return self._refused(language, audience)
        if intents_citizen.find_application_no(text):
            reply = tools["citizen.status"](user, language, text)
            reply.intent, reply.confidence = "task:citizen.status", 95
            reply.quick_replies = self._defaults(language, audience)
            return reply
        return None

    def _from_entry(
        self,
        best: matcher.Candidate,
        user: Any,
        language: str,
        audience: str,
        text: str,
        tools: Tools,
    ) -> Reply:
        if audience == ANONYMOUS and best.entry.audience == CITIZEN:
            return Reply(
                _text("signin", language),
                intent="signin",
                confidence=int(best.score),
                links=[{"label": _text("signin_label", language), "path": "/home"}],
            )
        return super()._from_entry(best, user, language, audience, text, tools)


class OfficerEngine(RuleEngine):
    """Staff with ``assistant.use``: public and officer questions, and permission-checked,
    zone-scoped, audited lookups."""

    tools = intents_officer.HANDLERS
    greeting = "officer_greeting"

    def audience(self, user: Any) -> str:
        return OFFICER

    def entry_audiences(self, audience: str) -> tuple[str, ...]:
        return ("all", OFFICER)

    def default_ids(self, audience: str) -> tuple[str, ...]:
        return ("off.find_vehicle", "off.tasks", "off.verify")

    def before_bank(
        self, text: str, user: Any, language: str, audience: str, tools: Tools
    ) -> Reply | None:
        found = identifiers.find(text)
        if found:
            reply = tools["officer.lookup"](user, language, text)
        elif intents_officer.name_asked(text):
            reply = tools["officer.find_person"](user, language, text)
        else:
            return None
        reply.confidence = 90
        return reply

    def no_match(
        self,
        text: str,
        user: Any,
        language: str,
        audience: str,
        ranked: list[matcher.Candidate],
    ) -> Reply:
        if intents_officer.looks_like_vehicle_number(text):  # a short plate, "01-0001"
            reply = self.tools["officer.find_vehicle"](user, language, text)
            reply.intent, reply.confidence = "task:officer.find_vehicle", 90
            return reply
        return super().no_match(text, user, language, audience, ranked)

    def _fallback(
        self, language: str, audience: str, ranked: list[matcher.Candidate] | None = None
    ) -> Reply:
        # the homepage's contact page is on the citizen origin and may not be reachable from
        # the officer portal: the officer gets the contact answer as a suggested question
        contact = self._questions([CONTACT_ENTRY], language, audience)
        picks = [q for q in self._picks(language, audience, ranked) if q not in contact]
        reply = super()._fallback(language, audience, ranked)
        reply.quick_replies = picks[: SUGGESTIONS - 1] + contact
        reply.links = []
        return reply


_CITIZEN = CitizenEngine()
# the officer engine alone can be replaced (X15): the citizen engine stays rule-based
_OFFICER_ENGINES: dict[str, Engine] = {"rule": OfficerEngine()}


def citizen_engine() -> Engine:
    return _CITIZEN


def officer_engine() -> Engine:
    """The officer engine named by the setting ``ASSISTANT_ENGINE`` (only ``rule`` exists)."""
    name = str(settings_store.get_value("ASSISTANT_ENGINE", default="rule"))
    return _OFFICER_ENGINES.get(name, _OFFICER_ENGINES["rule"])


def engine_for(user: Any) -> Engine:
    return officer_engine() if audience_of(user) == OFFICER else citizen_engine()
