"""Block data: one validator per block type (X10.8). ``validate(type, data)`` returns the cleaned
data or raises ``HOMEPAGE_INVALID``; nothing a block stores is trusted raw. A fee is only ever a
**code** (the amount is looked up from the fee table when the page is served), never a typed
number (hard rules 1 and 21)."""

from typing import Any

from apps.core.exceptions import BusinessRuleError
from apps.finance.enums import FeeCode

from . import sanitise
from .enums import ACTORS, SCREEN_TEMPLATES, BlockType

MAX_ITEMS = 60
MAX_TEXT = 600
MAX_RICH = 6000
CTA_STYLES = ("primary", "line", "gold")
FEE_CODES = {c.value for c in FeeCode} - {"FINE"}


def _bad(name: str, why: str) -> BusinessRuleError:
    return BusinessRuleError.from_code("HOMEPAGE_INVALID", name=name, why=why)


def _text(data: dict[str, Any], key: str, *, required: bool = False, limit: int = MAX_TEXT) -> str:
    value = data.get(key, "")
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise _bad(key, "a text")
    value = value.strip()
    if "\x00" in value:
        raise _bad(key, "no control characters")
    if required and not value:
        raise _bad(key, "required")
    if len(value) > limit:
        raise _bad(key, f"at most {limit} characters")
    return value


def _pair(data: dict[str, Any], key: str, *, required: bool = False, limit: int = MAX_TEXT) -> dict:
    """``key_bn`` and ``key_en`` together (rule 9)."""
    return {
        f"{key}_bn": _text(data, f"{key}_bn", required=required, limit=limit),
        f"{key}_en": _text(data, f"{key}_en", required=required, limit=limit),
    }


def _rich(data: dict[str, Any], key: str) -> dict[str, str]:
    out = {}
    for lang in ("bn", "en"):
        out[f"{key}_{lang}"] = sanitise.clean_html(_text(data, f"{key}_{lang}", limit=MAX_RICH))
    return out


def _items(data: dict[str, Any], key: str = "items") -> list[dict[str, Any]]:
    items = data.get(key, [])
    if items is None:
        items = []
    if not isinstance(items, list) or any(not isinstance(i, dict) for i in items):
        raise _bad(key, "a list")
    if len(items) > MAX_ITEMS:
        raise _bad(key, f"at most {MAX_ITEMS} items")
    return items


def _href(data: dict[str, Any], key: str = "href", *, required: bool = True) -> str:
    raw = _text(data, key, required=required, limit=300)
    if not raw:
        return ""
    clean = sanitise.safe_href(raw)
    if not clean:
        raise _bad(key, "a web address or a path on this site")
    return clean


def _fee_code(value: Any, name: str = "fee_code") -> str:
    if value in (None, ""):
        return ""
    if value not in FEE_CODES:
        raise _bad(name, "a code from the fee table")
    return str(value)


def _fee_codes(item: dict[str, Any]) -> list[str]:
    codes = item.get("fee_codes", [])
    if not isinstance(codes, list) or not 1 <= len(codes) <= 3:
        raise _bad("fee_codes", "one to three fee codes")
    return [_fee_code(c, "fee_codes") for c in codes]


def _title(data: dict[str, Any]) -> dict[str, str]:
    return _pair(data, "title", limit=200)


def _text_block(data: dict[str, Any]) -> dict[str, Any]:
    return {**_title(data), **_rich(data, "body")}


def _steps(data: dict[str, Any]) -> dict[str, Any]:
    layout = data.get("layout") or "list"
    if layout not in ("list", "three"):
        raise _bad("layout", "list or three")
    items = []
    for raw in _items(data):
        actor = raw.get("actor") or "you"
        if actor not in ACTORS:
            raise _bad("actor", ", ".join(ACTORS))
        items.append(
            {
                "actor": actor,
                **_pair(raw, "title", required=True, limit=200),
                **_pair(raw, "text"),
                "fee_code": _fee_code(raw.get("fee_code")),
                "fee_codes": [_fee_code(c, "fee_codes") for c in raw.get("fee_codes", []) or []],
            }
        )
    return {**_title(data), "layout": layout, "items": items}


def _checklist(data: dict[str, Any]) -> dict[str, Any]:
    items = [
        {**_pair(raw, "text", required=True, limit=300), "optional": bool(raw.get("optional"))}
        for raw in _items(data)
    ]
    return {**_title(data), "items": items}


def _fee_table(data: dict[str, Any]) -> dict[str, Any]:
    for raw in _items(data):
        for key in ("amount", "amount_text", "price"):
            if key in raw:
                raise _bad(key, "an amount cannot be typed; choose a fee code")
    items = [
        {
            "fee_codes": _fee_codes(raw),
            **_pair(raw, "label", limit=200),
            **_pair(raw, "when", limit=200),
            **_pair(raw, "note", limit=300),
        }
        for raw in _items(data)
    ]
    return {**_title(data), **_pair(data, "note", limit=300), "items": items}


def _picture_guide(data: dict[str, Any]) -> dict[str, Any]:
    steps = []
    for raw in _items(data, "steps"):
        screen = raw.get("screen") or ""
        media_id = raw.get("media_id") or ""
        if screen and screen not in SCREEN_TEMPLATES:
            raise _bad("screen", ", ".join(SCREEN_TEMPLATES))
        if not screen and not media_id:
            screen = "form"
        points = {}
        for lang in ("bn", "en"):
            pts = raw.get(f"points_{lang}", []) or []
            if not isinstance(pts, list) or len(pts) > 12:
                raise _bad(f"points_{lang}", "a list of at most 12 lines")
            points[f"points_{lang}"] = [
                _text({"p": p}, "p", required=True, limit=300) for p in pts if str(p).strip()
            ]
        steps.append(
            {
                "screen": screen,
                "media_id": str(media_id) if media_id else "",
                **_pair(raw, "title", required=True, limit=200),
                **points,
                **_pair(raw, "tip", limit=300),
            }
        )
    return {**_title(data), "steps": steps}


def _faq(data: dict[str, Any]) -> dict[str, Any]:
    items = [
        {**_pair(raw, "q", required=True, limit=300), **_rich(raw, "a")} for raw in _items(data)
    ]
    return {**_title(data), "items": items}


def _notices(data: dict[str, Any]) -> dict[str, Any]:
    limit = data.get("limit", 5)
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 50:
        raise _bad("limit", "a whole number from 1 to 50")
    return {**_title(data), "limit": limit}


def _contact(data: dict[str, Any]) -> dict[str, Any]:
    lines = [
        {**_pair(raw, "label", required=True, limit=100), **_pair(raw, "value", required=True)}
        for raw in _items(data, "lines")
    ]
    return {**_title(data), "lines": lines}


def _cta(data: dict[str, Any]) -> dict[str, Any]:
    style = data.get("style") or "primary"
    if style not in CTA_STYLES:
        raise _bad("style", ", ".join(CTA_STYLES))
    return {**_pair(data, "label", required=True, limit=100), "href": _href(data), "style": style}


def _hero(data: dict[str, Any]) -> dict[str, Any]:
    quick = []
    for raw in _items(data, "quick"):
        style = raw.get("style") or "line"
        if style not in CTA_STYLES:
            raise _bad("style", ", ".join(CTA_STYLES))
        quick.append(
            {**_pair(raw, "label", required=True, limit=100), "href": _href(raw), "style": style}
        )
    return {
        **_pair(data, "heading", limit=200),
        **_pair(data, "lead", limit=400),
        **_pair(data, "caption", limit=200),
        "quick": quick,
    }


def _plain(data: dict[str, Any]) -> dict[str, Any]:
    return {}


def _help_band(data: dict[str, Any]) -> dict[str, Any]:
    return {**_pair(data, "title", limit=200), **_pair(data, "text", limit=400)}


VALIDATORS = {
    BlockType.TEXT: _text_block,
    BlockType.STEPS: _steps,
    BlockType.CHECKLIST: _checklist,
    BlockType.FEE_TABLE: _fee_table,
    BlockType.PICTURE_GUIDE: _picture_guide,
    BlockType.FAQ: _faq,
    BlockType.NOTICES: _notices,
    BlockType.CONTACT: _contact,
    BlockType.CTA: _cta,
    BlockType.HERO: _hero,
    BlockType.SERVICE_CARDS: _plain,
    BlockType.STATUS_CHECK: _plain,
    BlockType.HELP_BAND: _help_band,
}


def validate(block_type: str, data: Any) -> dict[str, Any]:
    if block_type not in VALIDATORS:
        raise _bad("type", "a known block type")
    if not isinstance(data, dict):
        raise _bad("data", "an object")
    return VALIDATORS[BlockType(block_type)](data)


def media_ids(block_type: str, data: dict[str, Any]) -> list[str]:
    """Media a block points at (so a media file in use cannot be removed)."""
    if block_type == BlockType.PICTURE_GUIDE:
        return [s["media_id"] for s in data.get("steps", []) if s.get("media_id")]
    return []
