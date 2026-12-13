"""Reads for the homepage (X10.8): the working copy as a snapshot, the published version, and the
public rendering (language picked, fees looked up, city details filled in, notices windowed).

A **snapshot** is plain JSON with both languages; the public JSON is a snapshot turned into one
language. Fees are never in a snapshot: a block stores fee *codes* and ``render`` reads the amounts
from the fee table each time (cached for ``CACHE_SECONDS``, so a fee edit shows within a minute).
"""

from datetime import date
from decimal import Decimal
from typing import Any

from django.core.cache import cache
from django.utils import timezone

from apps.core import city, settings_store
from apps.core.exceptions import BusinessRuleError
from apps.finance import fees
from apps.finance.models import FeeType

from .enums import ACTORS, COLOURS, ICONS, SCREEN_TEMPLATES, BlockType, MenuPlace, PageKind
from .models import HomeMedia, HomeNotice, HomePage, HomeSite, HomeVersion

CACHE_SECONDS = 60
CACHE_PREFIX = "homepage:public:"
LANGS = ("bn", "en")


# ---------------------------------------------------------------- the working copy (the draft)
def _media_entry(m: HomeMedia) -> dict[str, Any]:
    return {
        "kind": m.kind,
        "mime": m.file.mime_type,
        "alt_bn": m.alt_bn,
        "alt_en": m.alt_en,
    }


def working_snapshot() -> dict[str, Any]:
    """The draft as one JSON document (what ``publish`` freezes and the preview shows)."""
    pages = []
    used_media: set[str] = set()
    for page in HomePage.objects.prefetch_related("blocks").order_by("position", "slug"):
        blocks = []
        for block in page.blocks.all():
            blocks.append(
                {
                    "id": str(block.pk),
                    "type": block.type,
                    "data": block.data,
                    "visible": block.is_visible,
                }
            )
            if block.type == BlockType.PICTURE_GUIDE:
                used_media.update(
                    s["media_id"] for s in block.data.get("steps", []) if s.get("media_id")
                )
        pages.append(
            {
                "id": str(page.pk),
                "slug": page.slug,
                "kind": page.kind,
                "title_bn": page.title_bn,
                "title_en": page.title_en,
                "summary_bn": page.summary_bn,
                "summary_en": page.summary_en,
                "colour": page.colour,
                "icon": page.icon,
                "menu": page.menu,
                "visible": page.is_visible,
                "apply_path": page.apply_path,
                "blocks": blocks,
            }
        )
    site = HomeSite.objects.first()
    logo = str(site.logo_id) if site and site.logo_id else ""
    hero = str(site.hero_id) if site and site.hero_id else ""
    used_media.update(m for m in (logo, hero) if m)
    notices = []
    for n in HomeNotice.objects.select_related("media").order_by("-on_date", "-created_at"):
        notices.append(
            {
                "id": str(n.pk),
                "date": n.on_date.isoformat(),
                "title_bn": n.title_bn,
                "title_en": n.title_en,
                "media_id": str(n.media_id) if n.media_id else "",
                "from": n.publish_from.isoformat() if n.publish_from else "",
                "until": n.publish_until.isoformat() if n.publish_until else "",
                "visible": n.is_visible,
                "is_new": n.is_new,
            }
        )
        if n.media_id:
            used_media.add(str(n.media_id))
    media = {
        str(m.pk): _media_entry(m)
        for m in HomeMedia.objects.select_related("file").filter(pk__in=used_media)
    }
    return {
        "site": {"logo": logo, "hero": hero},
        "pages": pages,
        "notices": notices,
        "media": media,
    }


def latest_version() -> HomeVersion | None:
    return HomeVersion.objects.order_by("-version").first()


def published_snapshot() -> tuple[int, dict[str, Any]] | None:
    row = latest_version()
    return (row.version, row.snapshot) if row else None


def has_unpublished_changes() -> bool:
    row = latest_version()
    current = working_snapshot()
    return row is None or _comparable(row.snapshot) != _comparable(current)


def _comparable(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Row ids are not part of the content: a restore makes new rows."""

    def strip(value: Any) -> Any:
        if isinstance(value, dict):
            return {k: strip(v) for k, v in value.items() if k != "id"}
        if isinstance(value, list):
            return [strip(v) for v in value]
        return value

    return strip(snapshot)


def versions() -> list[HomeVersion]:
    return list(HomeVersion.objects.select_related("published_by").order_by("-version")[:100])


def media_in_use(media_id: str) -> bool:
    """Is this media file used by the draft or by the latest published version?"""
    snapshot = working_snapshot()
    if media_id in snapshot["media"]:
        return True
    latest = latest_version()
    return bool(latest and media_id in latest.snapshot.get("media", {}))


# ---------------------------------------------------------------- the public rendering
def _pick(obj: dict[str, Any], key: str, lang: str) -> str:
    other = "en" if lang == "bn" else "bn"
    return str(obj.get(f"{key}_{lang}") or obj.get(f"{key}_{other}") or "")


def localise(value: Any, lang: str) -> Any:
    """``title_bn`` + ``title_en`` become ``title`` in ``lang``; every other key is kept."""
    if isinstance(value, list):
        return [localise(v, lang) for v in value]
    if not isinstance(value, dict):
        return value
    out: dict[str, Any] = {}
    done: set[str] = set()
    for key, val in value.items():
        if key.endswith("_bn") or key.endswith("_en"):
            base = key[:-3]
            if base in done:
                continue
            done.add(base)
            pair_bn, pair_en = value.get(f"{base}_bn"), value.get(f"{base}_en")
            if isinstance(pair_bn, list) or isinstance(pair_en, list):
                chosen = pair_bn if lang == "bn" else pair_en
                out[base] = chosen or (pair_en if lang == "bn" else pair_bn) or []
            else:
                out[base] = _pick(value, base, lang)
        else:
            out[key] = localise(val, lang)
    return out


def _amount(amount: Decimal) -> str:
    return format(amount.quantize(Decimal("0.01")).normalize(), "f")


def _fee(code: str, today: date) -> dict[str, Any]:
    """The fee table's answer for ``code`` today, or ``None`` amounts when it is not configured."""
    try:
        quote = fees.get_fee(code, on=today)
    except BusinessRuleError:
        return {"code": code, "amount": None, "name_bn": code, "name_en": code, "vat": False}
    row = FeeType.objects.filter(pk=quote.fee_type_id).first()
    return {
        "code": code,
        "amount": _amount(quote.amount),
        "name_bn": row.name_bn if row else code,
        "name_en": row.name_en if row else code,
        "vat": bool(row and row.vat_applicable),
    }


def _fee_bundle(codes: list[str], today: date, lang: str) -> dict[str, Any]:
    quotes = [_fee(c, today) for c in codes]
    return {
        "amounts": [q["amount"] for q in quotes],
        "name": _pick({"n_bn": quotes[0]["name_bn"], "n_en": quotes[0]["name_en"]}, "n", lang)
        if quotes
        else "",
        "vat": any(q["vat"] for q in quotes),
    }


def _site_texts(lang: str) -> dict[str, Any]:
    c = city.get_city()
    hours_bn = str(settings_store.get_value("CITY_OFFICE_HOURS_BN", default="") or "")
    hours_en = str(settings_store.get_value("CITY_OFFICE_HOURS_EN", default="") or "")
    return {
        "name": c.name_bn if lang == "bn" else c.name_en,
        "short": c.short_bn if lang == "bn" else c.code,
        "hotline": c.hotline,
        "address": c.address_bn if lang == "bn" else c.address_en,
        "hours": hours_bn if lang == "bn" else hours_en,
        "website": c.website,
    }


def _notice_open(n: dict[str, Any], today: date) -> bool:
    if not n.get("visible", True):
        return False
    start, end = n.get("from") or "", n.get("until") or ""
    return not (start and today.isoformat() < start) and not (end and today.isoformat() > end)


def _media_url(media_id: str, preview: str) -> str:
    base = f"media/{media_id}/"
    return f"{base}?preview={preview}" if preview else base


def render(
    snapshot: dict[str, Any],
    *,
    lang: str,
    version: int | None,
    preview: str = "",
    today: date | None = None,
) -> dict[str, Any]:
    """The public JSON of ``snapshot`` in ``lang``. ``media`` urls are relative to
    ``/api/v1/public/homepage/``."""
    today = today or timezone.localdate()
    media = snapshot.get("media", {})

    def media_ref(media_id: str) -> dict[str, Any] | None:
        entry = media.get(media_id)
        if not entry:
            return None
        return {"url": _media_url(media_id, preview), "alt": _pick(entry, "alt", lang)}

    pages = [p for p in snapshot.get("pages", []) if p.get("visible", True)]
    notices = [n for n in snapshot.get("notices", []) if _notice_open(n, today)]
    out_notices = []
    for n in notices:
        out_notices.append(
            {
                "id": n["id"],
                "date": n["date"],
                "title": _pick(n, "title", lang),
                "file": media_ref(n["media_id"]) if n.get("media_id") else None,
                "is_new": bool(n.get("is_new")),
            }
        )
    cards = [
        {
            "slug": p["slug"],
            "title": _pick(p, "title", lang),
            "summary": _pick(p, "summary", lang),
            "colour": p["colour"],
            "icon": p["icon"],
        }
        for p in pages
        if p["kind"] == PageKind.SERVICE
    ]
    texts = _site_texts(lang)
    out_pages = []
    for page in pages:
        blocks = []
        for block in page.get("blocks", []):
            if not block.get("visible", True):
                continue
            blocks.append(_render_block(block, lang, today, out_notices, cards, texts, media_ref))
        out_pages.append(
            {
                "slug": page["slug"],
                "kind": page["kind"],
                "title": _pick(page, "title", lang),
                "summary": _pick(page, "summary", lang),
                "colour": page["colour"],
                "icon": page["icon"],
                "apply_path": page.get("apply_path", ""),
                "blocks": blocks,
            }
        )

    def menu(places: tuple[str, ...]) -> list[dict[str, Any]]:
        return [
            {"slug": p["slug"], "kind": p["kind"], "title": _pick(p, "title", lang)}
            for p in pages
            if p["menu"] in places
        ]

    site = snapshot.get("site", {})
    return {
        "version": version,
        "lang": lang,
        "preview": bool(preview),
        "site": {
            **texts,
            "logo": media_ref(site.get("logo", "")) if site.get("logo") else None,
            "hero": media_ref(site.get("hero", "")) if site.get("hero") else None,
        },
        "menu": {
            "top": menu((MenuPlace.TOP, MenuPlace.BOTH)),
            "footer": menu((MenuPlace.FOOTER, MenuPlace.BOTH)),
        },
        "pages": out_pages,
        "notices": out_notices,
    }


def _render_block(
    block: dict[str, Any],
    lang: str,
    today: date,
    notices: list[dict[str, Any]],
    cards: list[dict[str, Any]],
    texts: dict[str, Any],
    media_ref: Any,
) -> dict[str, Any]:
    kind = block["type"]
    data = localise(block["data"], lang)
    raw = block["data"]
    out: dict[str, Any] = {"type": kind, **data}
    if kind == BlockType.STEPS:
        items = []
        for src, item in zip(raw.get("items", []), data.get("items", []), strict=False):
            codes = [c for c in [src.get("fee_code"), *src.get("fee_codes", [])] if c]
            item["fee"] = _fee_bundle(codes, today, lang) if codes else None
            items.append(item)
        out["items"] = items
    elif kind == BlockType.FEE_TABLE:
        items = []
        for src, item in zip(raw.get("items", []), data.get("items", []), strict=False):
            bundle = _fee_bundle(src["fee_codes"], today, lang)
            item["fee"] = bundle
            item["label"] = item.get("label") or bundle["name"]
            items.append(item)
        out["items"] = items
    elif kind == BlockType.PICTURE_GUIDE:
        for src, step in zip(raw.get("steps", []), out.get("steps", []), strict=False):
            step["image"] = media_ref(src["media_id"]) if src.get("media_id") else None
    elif kind == BlockType.NOTICES:
        out["items"] = notices[: int(raw.get("limit", 5))]
    elif kind == BlockType.CONTACT:
        out.update({k: texts[k] for k in ("hotline", "address", "hours")})
    elif kind == BlockType.SERVICE_CARDS:
        out["cards"] = cards
    elif kind == BlockType.HELP_BAND:
        out["hotline"] = texts["hotline"]
    return out


def public_payload(lang: str, *, preview: str = "") -> dict[str, Any] | None:
    """What ``GET /public/homepage/`` returns: the published version (cached for a minute), or
    ``None`` while nothing has been published. A preview shows the draft and is never cached."""
    if lang not in LANGS:
        lang = "bn"
    if preview:
        return render(working_snapshot(), lang=lang, version=None, preview=preview)
    key = f"{CACHE_PREFIX}{lang}"
    hit = cache.get(key)
    if hit is not None:
        return hit
    published = published_snapshot()
    if published is None:
        return None
    payload = render(published[1], lang=lang, version=published[0])
    cache.set(key, payload, CACHE_SECONDS)
    return payload


def invalidate() -> None:
    cache.delete_many([f"{CACHE_PREFIX}{lang}" for lang in LANGS])


def editor_options() -> dict[str, Any]:
    """What the editor may choose from: the block types, colours, icons, actors, screens, menu
    places and the fee codes with the amount the fee table gives today (shown, never typed)."""
    from . import blocks as blocks_mod

    today = timezone.localdate()
    fee_codes = []
    for code in sorted(blocks_mod.FEE_CODES):
        row = FeeType.objects.filter(code=code, is_active=True).order_by("-effective_from").first()
        if row is None:
            continue
        fee_codes.append(
            {
                "code": code,
                "name_bn": row.name_bn,
                "name_en": row.name_en,
                "amount": _fee(code, today)["amount"],
            }
        )
    return {
        "block_types": [t.value for t in BlockType],
        "colours": list(COLOURS),
        "icons": list(ICONS),
        "actors": list(ACTORS),
        "screens": list(SCREEN_TEMPLATES),
        "menus": [m.value for m in MenuPlace],
        "fee_codes": fee_codes,
    }


def media_servable(media_id: str, *, preview: bool) -> bool:
    """A file is public only when the latest published version lists it (or, for a signed preview,
    the draft does)."""
    if preview:  # the editor's library also shows pictures no block uses yet
        return HomeMedia.objects.filter(pk=media_id, is_active=True).exists()
    latest = latest_version()
    return bool(latest and media_id in latest.snapshot.get("media", {}))
