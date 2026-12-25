"""The question bank (X10.5): ``data/qa_bn.json`` and ``data/qa_en.json``, edited as JSON in the
repository (``MANUALS.md`` §22 says how). An entry has an ``id`` (the same in both languages), a
``group``, an ``audience`` (``all`` is also answered to a visitor who is not signed in; ``citizen``
and ``officer`` only to those users), the asking variants ``q``, the answer ``a``, optional
``links`` (``{"label", "path"}``), ``next`` (ids of follow-up questions shown as chips) and an
optional ``task`` (a data intent that runs instead of the fixed answer).

Answers never hold a typed fee, limit or validity: they use placeholders that are filled when the
answer is given — ``{fee:CODE}``, ``{rule:CODE}``, ``{nid_limit}``, ``{setting:KEY}`` and the city
words ``{city}``, ``{city_name}``, ``{hotline}``, ``{address}``, ``{website}``.
"""

import json
import logging
import re
from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache
from typing import Any

from django.conf import settings as django_settings

from apps.core import city, rules, settings_store
from apps.core.i18n import bn_digits

from .normalise import DATA

logger = logging.getLogger(__name__)

LANGS = ("bn", "en")
AUDIENCES = ("all", "citizen", "officer")
_PLACEHOLDER = re.compile(
    r"\{(fee|rule|setting|env):([A-Z0-9_]+)\}|\{(nid_limit|city|city_name|hotline|address|website)\}"
)
# an optional city detail (hotline, address, website) that nobody has filled in
NOT_PUBLISHED = {"bn": "(এখনো প্রকাশ করা হয়নি)", "en": "(not published yet)"}
UNKNOWN = {"bn": "(ফি ও সীমার তালিকা দেখুন)", "en": "(see the fee table)"}


@dataclass(frozen=True)
class Entry:
    id: str
    group: str
    audience: str
    questions: tuple[str, ...]
    answer: str
    links: tuple[dict[str, str], ...] = ()
    next: tuple[str, ...] = ()
    task: str = ""
    extra: dict[str, Any] = field(default_factory=dict, compare=False)


@lru_cache(maxsize=2)
def load(lang: str) -> tuple[Entry, ...]:
    raw: list[dict[str, Any]] = json.loads((DATA / f"qa_{lang}.json").read_text("utf-8"))
    out: list[Entry] = []
    for row in raw:
        out.append(
            Entry(
                id=row["id"],
                group=row["group"],
                audience=row.get("audience", "all"),
                questions=tuple(row["q"]),
                answer=row["a"],
                links=tuple(row.get("links", ())),
                next=tuple(row.get("next", ())),
                task=row.get("task", ""),
            )
        )
    return tuple(out)


def by_id(lang: str) -> dict[str, Entry]:
    return {e.id: e for e in load(lang)}


def clear_cache() -> None:
    load.cache_clear()


def _number(value: Any, lang: str) -> str:
    text = (
        f"{int(Decimal(str(value))):,}"
        if Decimal(str(value)) == int(Decimal(str(value)))
        else str(value)
    )
    return bn_digits(text) if lang == "bn" else text


def _value(value: Any, lang: str) -> str:
    """A number, or a list of numbers as ``60, 30, 7``."""
    if isinstance(value, list | tuple):
        return ", ".join(_number(v, lang) for v in value)
    if value is None or isinstance(value, dict | bool):
        raise ValueError("not a plain value")
    return _number(value, lang)


def _fill_one(kind: str | None, key: str | None, plain: str | None, lang: str) -> str:
    try:
        if kind == "fee" and key:
            from apps.finance import fees

            return _number(fees.get_fee(key).amount, lang)
        if kind == "rule" and key:
            return _value(rules.get(key), lang)
        if kind == "setting" and key:
            return _value(settings_store.get_value(key), lang)
        if kind == "env" and key:
            return _value(getattr(django_settings, key), lang)
        if plain == "nid_limit":
            return _number(rules.nid_limit().limit, lang)
        c = city.get_city()
        if plain == "city":
            return c.short_bn if lang == "bn" else c.short_en
        if plain == "city_name":
            return c.name_bn if lang == "bn" else c.name_en
        if plain == "hotline":
            return (bn_digits(c.hotline) if lang == "bn" else c.hotline) or NOT_PUBLISHED[lang]
        if plain == "address":
            return (c.address_bn if lang == "bn" else c.address_en) or NOT_PUBLISHED[lang]
        if plain == "website":
            return c.website or NOT_PUBLISHED[lang]
    except Exception:  # a fee not set yet, a missing rule: say so instead of failing the answer
        logger.info("assistant placeholder %s:%s could not be filled", kind or plain, key)
    return UNKNOWN[lang]


def fill(text: str, lang: str) -> str:
    """Fill the placeholders of an answer from the fee table, the rules, the settings and the
    city. A value that cannot be read becomes a neutral phrase: a typed number is never used."""
    return _PLACEHOLDER.sub(lambda m: _fill_one(m.group(1), m.group(2), m.group(3), lang), text)


def placeholders_of(text: str) -> list[tuple[str, str]]:
    """``[(kind, key)]`` of every placeholder in a text (used by the bank's own test)."""
    return [(m.group(1) or m.group(3), m.group(2) or "") for m in _PLACEHOLDER.finditer(text)]
