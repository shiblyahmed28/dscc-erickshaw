"""Rendering notification templates with a restricted Django template engine.

A template may contain text, ``{{ variables }}`` (only those the event offers), ``{% if %}`` and
comments; anything else (``load``, ``include``, ``extends``, ``for`` ...) is refused when the
template is saved. The context holds only the whitelisted values of the event, flattened to the
recipient's language (a ``{"bn": .., "en": ..}`` pair picks one, a date or a time is written per
language).
"""

import re
from datetime import date, time
from typing import Any

from django.template import Context, Engine, TemplateSyntaxError
from django.template.base import Node, NodeList, TextNode, VariableNode
from django.template.defaulttags import CommentNode, IfNode

from apps.compliance.documents import date_bn, date_en
from apps.core.i18n import bn_digits

from . import catalogue

SUBJECT_MAX = 120
SMS_MAX = 160
# counts, days and money: written in Bangla digits in a Bangla message (X18 B-110). A number that
# is a code, such as an application or licence number, keeps the digits it is printed with.
NUMBER_KEYS = frozenset(
    {
        "amount", "attempt_no", "attempts_left", "cap", "changed", "count", "days_left",
        "fee_amount", "limit", "quota", "sent", "sla_days", "total",
    }
)  # fmt: skip
_ENGINE = Engine(autoescape=True, debug=False)
ALLOWED_NODES = (TextNode, VariableNode, IfNode, CommentNode)


class TemplateProblem(ValueError):
    """A template that cannot be saved: ``code`` says why, ``detail`` names the part."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


def _walk(nodes: NodeList) -> list[Node]:
    found: list[Node] = []
    for node in nodes:
        found.append(node)
        for attr in node.child_nodelists:
            child = getattr(node, attr, None)
            if isinstance(child, NodeList):
                found.extend(_walk(child))
        if isinstance(node, IfNode):
            for _, nodelist in node.conditions_nodelists:
                found.extend(_walk(nodelist))
    return found


def validate(text: str, event_code: str) -> None:
    """Raise ``TemplateProblem`` when the text is not a valid, allowed template of this event."""
    try:
        template = _ENGINE.from_string(text)
    except TemplateSyntaxError as exc:
        if "tag library" in str(exc):  # {% load %} of anything: no library is available here
            raise TemplateProblem("TEMPLATE_TAG_FORBIDDEN", "load") from exc
        raise TemplateProblem("TEMPLATE_SYNTAX", str(exc)) from exc
    allowed = set(catalogue.variables_of(event_code))
    for node in _walk(template.nodelist):
        if not isinstance(node, ALLOWED_NODES):
            raise TemplateProblem("TEMPLATE_TAG_FORBIDDEN", type(node).__name__)
        if isinstance(node, VariableNode):
            name = str(node.filter_expression.var).split(".")[0]
            if name not in allowed:
                raise TemplateProblem("TEMPLATE_VARIABLE_UNKNOWN", name)


def flatten(values: dict[str, Any], lang: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in values.items():
        if isinstance(value, dict) and {"bn", "en"} <= set(value):
            out[key] = value[lang] or value["bn"]
        elif isinstance(value, date):
            out[key] = date_bn(value) if lang == "bn" else date_en(value)
        elif isinstance(value, time):
            clock = value.strftime("%H:%M")
            out[key] = bn_digits(clock) if lang == "bn" else clock
        elif value is None:
            out[key] = ""
        elif lang == "bn" and key in NUMBER_KEYS:
            out[key] = bn_digits(value)
        else:
            out[key] = value
    return out


_LOOSE_SEPARATOR = re.compile(r"^[ \t]*·[ \t]*|[ \t]*·[ \t]*$", re.MULTILINE)


def render(text: str, values: dict[str, Any], lang: str) -> str:
    """Render ``text`` with ``values`` flattened to ``lang``. Unknown variables render empty."""
    from apps.core import city

    # the city's name is always available to a template (X2.5); an event's own value wins
    merged = {**city.message_values(), **values}
    out = _ENGINE.from_string(text).render(Context(flatten(merged, lang), autoescape=False))
    # "{{ type }} · {{ zone }}": a licence has no zone, and the separator stayed at the end
    return _LOOSE_SEPARATOR.sub("", out).strip()


def render_subject(text: str, values: dict[str, Any], lang: str) -> str:
    return " ".join(render(text, values, lang).split())[:SUBJECT_MAX]
