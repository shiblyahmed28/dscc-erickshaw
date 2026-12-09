"""Answer a message and write the anonymised log line (X10.5). The engine is chosen by the setting
``ASSISTANT_ENGINE``; this module is the only writer of the log."""

from typing import Any

from .engine import get_engine
from .models import AssistantLog
from .normalise import has_long_digit_run
from .reply import Reply

FALLBACK_INTENT = "fallback"


def storable(text: str) -> bool:
    """False for a text that may hold personal data: ten or more digits in a row (also when the
    digits are split by spaces or dashes) or an e-mail address."""
    return not has_long_digit_run(text, 10) and "@" not in text


def log(*, reply: Reply, message: str) -> AssistantLog:
    answered = reply.intent != FALLBACK_INTENT
    text = ""
    if not answered and storable(message):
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
    *, user: Any, message: str, lang: str | None, context: dict[str, Any] | None = None
) -> Reply:
    reply = get_engine().answer(message, user, lang, context)
    log(reply=reply, message=message)
    return reply
