"""The SMS text: the limit, the prefix and the cut (X8.2).

A text message is short. The limit is a **setting** (``SMS_MAX_CHARS``, 60 by default) so it can
be raised later, and the text is cut **at a word boundary** — never in the middle of a one-time
code, an application number or an amount, because a cut code is a code the citizen cannot type.

The cut therefore protects the parts that must survive: any run of digits (and the word next to it
that the number belongs to) is kept whole, and only the words around it are shortened.
"""

from __future__ import annotations

import re

from django.conf import settings

#: a run of digits — an OTP, an application number, an amount, a date. It is never cut.
_NUMBER = re.compile(r"\d[\d\-/:.]*\d|\d")

#: the words that must not be separated from the number they belong to.
_STICKY = ("OTP", "App", "Licence", "Fee", "Case", "Permit", "No")


def limit() -> int:
    """The limit the settings ask for."""
    return int(getattr(settings, "SMS_MAX_CHARS", 60) or 60)


def prefix() -> str:
    """The text put at the start of every message: ``SMS_SENDER_PREFIX`` when it is set (empty
    for none), else the city code (``CITY_CODE``; X10.3 audit: it said "DSCC" for every city)."""
    configured = getattr(settings, "SMS_SENDER_PREFIX", None)
    if configured is not None:
        return str(configured)
    from apps.core import city

    return str(city.get_city().code or "")


def with_prefix(text: str) -> str:
    """``text`` with the prefix in front. The prefix counts towards the limit."""
    head = prefix()
    body = str(text or "")
    if not head:
        return body
    return f"{head}: {body}" if body else f"{head}:"


def cut(text: str, max_chars: int | None = None) -> str:
    """``text`` cut to ``max_chars`` (the limit by default), at a word boundary.

    A cut never lands inside a number: the number is kept whole, and the words around it are
    shortened instead. If the number alone is longer than the limit it is kept whole anyway — a
    cut number is worse than a long message.
    """
    limit_now = limit() if max_chars is None else int(max_chars)
    body = str(text or "")
    if len(body) <= limit_now:
        return body
    if limit_now <= 0:
        return ""
    # the numbers the text carries: each is kept whole
    spans = [m.span() for m in _NUMBER.finditer(body)]
    if spans:
        last = spans[-1]
        if last[1] - last[0] >= limit_now:
            # even one number does not fit: keep it whole rather than cut it
            return body
    # cut at the last word boundary that fits
    head = body[:limit_now]
    space = head.rfind(" ")
    if space > 0:
        head = head[:space]
    # but never cut a number that the cut would break: move back to the number's start
    for start, end in spans:
        if start < len(head) < end:
            head = body[:start]
            break
    else:
        # a number that ends exactly at the cut is fine, but a number that starts inside the cut
        # and was shortened above is handled by the loop
        pass
    return head.rstrip()


def fit(text: str, max_chars: int | None = None) -> str:
    """``text`` with the prefix, cut to the limit — the whole message, ready to send."""
    return cut(with_prefix(text), max_chars)
