# ruff: noqa: E501, RUF001, RUF028
"""The look of each UI style as data (X12.2): which tokens an administrator may change, what each
may hold, the built-in values, the contrast rules and the CSS they become.

Nothing an administrator types reaches CSS unchecked: a colour must be ``#RRGGBB``, the radius a
whole number, a font one of ``FONTS`` (the stack comes from here, never from the request), the text
size one of two words, and an unknown token name is refused. ``render_css`` writes only values that
passed ``validate``.

The built-in values must equal the palettes in ``frontend/src/shared/theme/tokens.css``
(``infra/scripts/check_theme_defaults.py`` compares them in ``make ci``).
"""

import re
from dataclasses import dataclass
from typing import Any

from .exceptions import BusinessRuleError

STYLES = ("classic", "nothi", "poth")
COLOUR, RADIUS, FONT, SIZE = "colour", "radius", "font", "size"
_HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
RADIUS_MAX = 18
SIZES = ("normal", "large")
LARGE_PX = "17px"
NORMAL_PX = {"classic": "15px", "nothi": "15.5px", "poth": "15.5px"}

# classic's tokens are the `dscc` skin's; the other skins are not editable
SELECTORS = {
    "classic": "html:root[data-skin='dscc']:not([data-ui='nothi']):not([data-ui='poth'])",
    "nothi": "html:root[data-ui='nothi']",
    "poth": "html:root[data-ui='poth']",
}


@dataclass(frozen=True)
class TokenDef:
    key: str  # the name in the API; the CSS variable is ``--<key>``
    kind: str
    group: str
    label_bn: str
    label_en: str
    hint_bn: str = ""
    hint_en: str = ""


def _t(key: str, kind: str, group: str, bn: str, en: str, hbn: str = "", hen: str = "") -> TokenDef:
    return TokenDef(key, kind, group, bn, en, hbn, hen)


TOKENS: tuple[TokenDef, ...] = (
    _t("bg", COLOUR, "base", "পটভূমি", "Page background", "পাতার পেছনের রং", "Behind the page"),
    _t("surface", COLOUR, "base", "কার্ড", "Card", "প্যানেল ও টেবিল", "Panels and tables"),
    _t("ink", COLOUR, "base", "লেখা", "Text", "মূল লেখার রং", "The main text colour"),
    _t("muted", COLOUR, "base", "হালকা লেখা", "Muted text", "সাহায্য ও তারিখ", "Help and dates"),
    _t("line", COLOUR, "base", "দাগ", "Lines", "বর্ডার ও ভাগ", "Borders and dividers"),
    _t(
        "soft", COLOUR, "base", "হালকা পটভূমি", "Soft background", "নির্বাচিত সারি ও ট্যাব", "Selected rows"
    ),
    _t("top", COLOUR, "brand", "উপরের বার", "Top bar", "মেনু বারের পটভূমি", "Background of the bar"),
    _t("top-ink", COLOUR, "brand", "বারের লেখা", "Top bar text"),
    _t(
        "side",
        COLOUR,
        "brand",
        "পাশের মেনু",
        "Side menu",
        "বাঁ পাশের মেনুর পটভূমি",
        "Left menu background",
    ),
    _t("side-ink", COLOUR, "brand", "মেনুর লেখা", "Side menu text"),
    _t("side-active", COLOUR, "brand", "মেনুর নির্বাচিত", "Side menu, current page"),
    _t("brand", COLOUR, "brand", "মূল বোতাম", "Main button"),
    _t("primary-ink", COLOUR, "brand", "বোতামের লেখা", "Main button text"),
    _t("signal", COLOUR, "brand", "সিগন্যাল", "Signal", '"এখন এটি" রং', 'The "this one, now" colour'),
    _t("signal-ink", COLOUR, "brand", "সিগন্যালের লেখা", "Signal text"),
    _t(
        "accent",
        COLOUR,
        "brand",
        "সতর্কতা রং",
        "Accent",
        "ত্রুটি, ফোকাস ও গুরুত্বপূর্ণ চিহ্ন",
        "Errors and marks",
    ),
    _t("good", COLOUR, "status", "অনুমোদিত", "Approved"),
    _t("warn", COLOUR, "status", "চলছে", "In progress"),
    _t("bad", COLOUR, "status", "বাতিল / দেরি", "Rejected / late"),
    _t("radius", RADIUS, "shape", "কোনার গোলাই", "Corner radius", "০–১৮ পিক্সেল", "0 to 18 px"),
    _t("font-head", FONT, "font", "শিরোনামের ফন্ট", "Heading font"),
    _t("font-sans", FONT, "font", "লেখার ফন্ট", "Text font"),
    _t("font-num", FONT, "font", "সংখ্যা ও নম্বরের ফন্ট", "Numbers and IDs font"),
    _t("text-size", SIZE, "font", "লেখার আকার", "Text size", "সাধারণ বা বড়", "Normal or large"),
)
TOKEN_BY_KEY = {t.key: t for t in TOKENS}

# id -> (label_bn, label_en, CSS stack). The only fonts a theme may name; each is a bundled
# package of the frontend (`src/shared/style/fonts/`), so nothing is fetched from outside.
FONTS: dict[str, tuple[str, str, str]] = {
    "hind": ("হিন্দ শিলিগুড়ি", "Hind Siliguri", "'Hind Siliguri', 'Noto Sans Bengali', system-ui, sans-serif"),
    "anek": ("অনেক বাংলা", "Anek Bangla", "'Anek Bangla Variable', 'Noto Sans Bengali', system-ui, sans-serif"),
    "noto-sans": ("নোটো সান্স বেঙ্গলি", "Noto Sans Bengali", "'Noto Sans Bengali', 'Archivo Variable', system-ui, sans-serif"),
    "tiro": ("তিরো বাংলা", "Tiro Bangla", "'Tiro Bangla', 'Noto Serif Bengali', serif"),
    "plex-mono": ("আইবিএম প্লেক্স মনো", "IBM Plex Mono", "'IBM Plex Mono', ui-monospace, monospace"),
    "archivo": ("আর্কিভো", "Archivo", "'Archivo Variable', 'Anek Bangla Variable', sans-serif"),
}  # fmt: skip

_COMMON = {"text-size": "normal"}
DEFAULTS: dict[str, dict[str, Any]] = {
    "classic": {
        "bg": "#EEF3F0", "surface": "#FFFFFF", "ink": "#10231B", "muted": "#5A6B63",
        "line": "#DBE4DF", "soft": "#E4EFE9",
        "top": "#006A4E", "top-ink": "#FFFFFF", "side": "#00553E", "side-ink": "#E3F2EA",
        "side-active": "#0B8A64", "brand": "#006A4E", "primary-ink": "#FFFFFF",
        "signal": "#C98A00", "signal-ink": "#10231B", "accent": "#D62839",
        "good": "#1A8F5A", "warn": "#C98A00", "bad": "#D62839",
        "radius": 8, "font-head": "hind", "font-sans": "hind", "font-num": "hind", **_COMMON,
    },
    "nothi": {
        "bg": "#F4EFE4", "surface": "#FFFDF8", "ink": "#1E2430", "muted": "#555C68",
        "line": "#D9CFBB", "soft": "#EBE4D4",
        "top": "#FFFDF8", "top-ink": "#1E2430", "side": "#1B2130", "side-ink": "#CFD3DC",
        "side-active": "#2F3850", "brand": "#B8321F", "primary-ink": "#FFFFFF",
        "signal": "#D9951A", "signal-ink": "#1E2430", "accent": "#B8321F",
        "good": "#23407A", "warn": "#8A5A05", "bad": "#B8321F",
        "radius": 2, "font-head": "tiro", "font-sans": "anek", "font-num": "plex-mono", **_COMMON,
    },
    "poth": {
        "bg": "#F4F3EF", "surface": "#FFFFFF", "ink": "#121418", "muted": "#5B6069",
        "line": "#E3E0D8", "soft": "#EDEBE5",
        "top": "#121418", "top-ink": "#E9E7E1", "side": "#121418", "side-ink": "#E9E7E1",
        "side-active": "#33363E", "brand": "#121418", "primary-ink": "#FFFFFF",
        "signal": "#FFC629", "signal-ink": "#121418", "accent": "#CF3D29",
        "good": "#2447C9", "warn": "#8F5A00", "bad": "#CF3D29",
        "radius": 4, "font-head": "anek", "font-sans": "noto-sans", "font-num": "archivo", **_COMMON,
    },
}  # fmt: skip


@dataclass(frozen=True)
class Pair:
    id: str
    a: str  # the text (or mark) colour
    b: str  # what it sits on
    minimum: float
    label_bn: str
    label_en: str


PAIRS: tuple[Pair, ...] = (
    Pair("ink-bg", "ink", "bg", 4.5, "লেখা / পটভূমি", "Text / background"),
    Pair("ink-surface", "ink", "surface", 4.5, "লেখা / কার্ড", "Text / card"),
    Pair("muted-surface", "muted", "surface", 4.5, "হালকা লেখা / কার্ড", "Muted text / card"),
    Pair("muted-bg", "muted", "bg", 4.5, "হালকা লেখা / পটভূমি", "Muted text / background"),
    Pair("ink-soft", "ink", "soft", 4.5, "লেখা / নির্বাচিত সারি", "Text / selected row"),
    Pair("accent-surface", "accent", "surface", 4.5, "লিংক ও ত্রুটির লেখা / কার্ড", "Links and error text / card"),
    Pair("top-ink-top", "top-ink", "top", 4.5, "বারের লেখা / বার", "Top bar text / bar"),
    Pair("side-ink-side", "side-ink", "side", 4.5, "মেনুর লেখা / মেনু", "Menu text / menu"),
    Pair("side-ink-active", "side-ink", "side-active", 4.5, "মেনুর লেখা / নির্বাচিত", "Menu text / current item"),
    Pair("primary-brand", "primary-ink", "brand", 4.5, "বোতামের লেখা / বোতাম", "Button text / button"),
    Pair("signal", "signal-ink", "signal", 4.5, "সিগন্যালের লেখা / সিগন্যাল", "Signal text / signal"),
    Pair("good-surface", "good", "surface", 3.0, "অনুমোদিত / কার্ড", "Approved / card"),
    Pair("warn-surface", "warn", "surface", 3.0, "চলছে / কার্ড", "In progress / card"),
    Pair("bad-surface", "bad", "surface", 3.0, "বাতিল / কার্ড", "Rejected / card"),
)  # fmt: skip


def _bad(key: str, why: str) -> BusinessRuleError:
    return BusinessRuleError.from_code("THEME_INVALID", name=key, why=why)


def read_stored(style: str, tokens: Any) -> dict[str, Any]:
    """The token set of a row already stored: like ``validate`` but forgiving, so one row that a
    later release no longer understands (a renamed or removed token, a hand edit) is shown with the
    built-in value for what it cannot read, and does not lock the editor for every administrator.
    New input is always checked with ``validate``; so is a publish."""
    if not isinstance(tokens, dict):
        return validate(style, {})
    readable: dict[str, Any] = {}
    for key, value in tokens.items():
        try:
            validate(style, {key: value})
        except BusinessRuleError:
            continue
        readable[key] = value
    return validate(style, readable)


def validate(style: str, tokens: Any) -> dict[str, Any]:
    """The full, normalised token set of ``style``: the given values over the built-in ones. An
    unknown style or token, or a value outside its rule, is refused."""
    if style not in STYLES:
        raise _bad("style", "classic, nothi or poth")
    if not isinstance(tokens, dict):
        raise _bad("tokens", "an object")
    out: dict[str, Any] = dict(DEFAULTS[style])
    for key, value in tokens.items():
        definition = TOKEN_BY_KEY.get(key) if isinstance(key, str) else None
        if definition is None:
            raise _bad(str(key)[:40], "a known token")
        if definition.kind == COLOUR:
            if not isinstance(value, str) or not _HEX.fullmatch(value):
                raise _bad(key, "a colour such as #1A2B3C")
            out[key] = value.upper()
        elif definition.kind == RADIUS:
            if (
                isinstance(value, bool)
                or not isinstance(value, int)
                or not 0 <= value <= RADIUS_MAX
            ):
                raise _bad(key, f"a whole number from 0 to {RADIUS_MAX}")
            out[key] = value
        elif definition.kind == FONT:
            if not isinstance(value, str) or value not in FONTS:
                raise _bad(key, "one of the listed fonts")
            out[key] = value
        else:
            if value not in SIZES:
                raise _bad(key, "normal or large")
            out[key] = value
    return out


def _channel(value: int) -> float:
    c = value / 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def luminance(colour: str) -> float:
    r, g, b = (int(colour[i : i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def ratio(a: str, b: str) -> float:
    """The WCAG 2 contrast ratio of two ``#RRGGBB`` colours (1 to 21)."""
    la, lb = luminance(a), luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def contrast_report(style: str, tokens: dict[str, Any]) -> list[dict[str, Any]]:
    """Every pair with its ratio. A pair whose two colours are the built-in ones is shown but not
    held against the minimum: those values ship with the system and are not the administrator's
    choice (``builtin``)."""
    base = DEFAULTS[style]
    rows = []
    for pair in PAIRS:
        value = ratio(tokens[pair.a], tokens[pair.b])
        builtin = tokens[pair.a] == base[pair.a] and tokens[pair.b] == base[pair.b]
        rows.append(
            {
                "id": pair.id,
                "a": pair.a,
                "b": pair.b,
                "minimum": pair.minimum,
                "ratio": round(value, 2),  # shown; the decision below uses the exact value
                "builtin": builtin,
                "ok": builtin or value >= pair.minimum,
                "label_bn": pair.label_bn,
                "label_en": pair.label_en,
            }
        )
    return rows


def compact(style: str, tokens: dict[str, Any]) -> dict[str, Any]:
    """Only what differs from the built-in look: a published look then follows later changes to
    the built-in values of what the administrator never touched."""
    return {k: v for k, v in tokens.items() if v != DEFAULTS[style][k]}


def fonts_used(tokens: dict[str, Any]) -> list[str]:
    return sorted({tokens[k] for k in ("font-head", "font-sans", "font-num")})


def render_css(style: str, tokens: dict[str, Any], *, note: str = "") -> str:
    """The rule for one style. Only validated values are written; the font stack and the sizes
    come from this module."""
    t = validate(style, tokens)  # again: a stored row is not trusted to be clean
    lines = []
    for d in TOKENS:
        if d.kind == COLOUR:
            lines.append(f"--{d.key}:{t[d.key]};")
        elif d.kind == RADIUS:
            lines.append(f"--radius:{t['radius']}px;")
        elif d.kind == FONT:
            lines.append(f"--{d.key}:{FONTS[t[d.key]][2]};")
        else:
            px = LARGE_PX if t["text-size"] == "large" else NORMAL_PX[style]
            lines.append(f"--font-size-base:{px};")
    head = f"/* {style}{note} */\n" if note else ""
    return f"{head}{SELECTORS[style]}{{{''.join(lines)}}}\n"


def metadata() -> dict[str, Any]:
    """What the editor needs to draw itself, from the one place that defines it."""
    return {
        "tokens": [
            {
                "key": d.key,
                "kind": d.kind,
                "group": d.group,
                "label_bn": d.label_bn,
                "label_en": d.label_en,
                "hint_bn": d.hint_bn,
                "hint_en": d.hint_en,
            }
            for d in TOKENS
        ],  # fmt: skip
        "fonts": [
            {"id": k, "label_bn": v[0], "label_en": v[1], "stack": v[2]} for k, v in FONTS.items()
        ],
        "pairs": [
            {
                "id": p.id,
                "a": p.a,
                "b": p.b,
                "minimum": p.minimum,
                "label_bn": p.label_bn,
                "label_en": p.label_en,
            }
            for p in PAIRS
        ],  # fmt: skip
        "radius_max": RADIUS_MAX,
        "base_px": {**NORMAL_PX, "large": LARGE_PX},
        "defaults": DEFAULTS,
    }
