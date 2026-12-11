"""Answer a message and write the anonymised log line (X10.5). The engine is chosen by the setting
``ASSISTANT_ENGINE``; this module is the only writer of the log."""

from typing import Any

from . import identifiers
from .engine import citizen_engine, officer_engine
from .models import AssistantLog
from .normalise import has_long_digit_run
from .reply import OFFICER, Reply

FALLBACK_INTENT = "fallback"


def storable(text: str) -> bool:
    """False for a text that may hold personal data: ten or more digits in a row (also when the
    digits are split by spaces or dashes), an e-mail address, or anything that points at one
    record (X14: a plate, a chassis or application number)."""
    return not has_long_digit_run(text, 10) and "@" not in text and not identifiers.find(text)


def log(*, reply: Reply, message: str) -> AssistantLog:
    answered = reply.intent != FALLBACK_INTENT
    text = ""
    # an officer's words may be a person's name: never kept (X14), whatever they hold
    if not answered and reply.audience != OFFICER and storable(message):
        text = message.strip()[:300]
    return AssistantLog.objects.create(
        audience=reply.audience,
        lang=reply.lang,
        intent=reply.intent[:60],
        matched_id=reply.matched_id,
        confidence=max(0, min(100, reply.confidence)),
        answered=answered,
        text=text,
    )


def respond(
    *,
    audience: str,
    user: Any,
    message: str,
    lang: str | None,
    context: dict[str, Any] | None = None,
) -> Reply:
    """``audience`` is the endpoint's: ``officer`` goes to the officer engine, anything else to
    the citizen engine."""
    engine = officer_engine() if audience == OFFICER else citizen_engine()
    reply = engine.answer(message, user, lang, context)
    log(reply=reply, message=message)
    return reply
