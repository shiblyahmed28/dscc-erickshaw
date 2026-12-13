"""Writes for the homepage (X10.8, ADR-X119). Every write is audited and takes the ``homepage``
advisory lock, so two administrators never interleave a publish with an edit. Reads are in
``selectors``."""

import io
from typing import Any

import filetype
from django.core import signing
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection, transaction
from django.db.models import Max
from django.utils import timezone
from PIL import Image, ImageOps

from apps.core import audit, files, settings_store
from apps.core.enums import AuditAction, FilePurpose
from apps.core.exceptions import BusinessRuleError

from . import blocks as block_rules
from . import selectors
from .enums import COLOURS, ICONS, MediaKind, MenuPlace, PageKind
from .models import HomeBlock, HomeMedia, HomeNotice, HomePage, HomeSite, HomeVersion

PREVIEW_SALT = "homepage.preview"
PREVIEW_MAX_AGE = 15 * 60
IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp"}
MAX_PIXELS = 24_000_000


def _lock() -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ["homepage"])


def _bad(name: str, why: str) -> BusinessRuleError:
    return BusinessRuleError.from_code("HOMEPAGE_INVALID", name=name, why=why)


def _audit(actor: Any, action: str, entity: str, pk: Any, before: Any, after: Any) -> None:
    audit.record(
        actor=actor, action=action, entity=f"homepage.{entity}", entity_id=pk,
        before=before, after=after,
    )  # fmt: skip


def _row(obj: Any, *fields: str) -> dict[str, Any]:
    return audit.snapshot(obj, fields or None)


# ---------------------------------------------------------------- pages
def _page_values(values: dict[str, Any], *, current: HomePage | None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    texts = ("title_bn", "title_en", "summary_bn", "summary_en")
    for key in texts:
        if key in values or current is None:
            value = str(values.get(key) or "").strip()
            if key.startswith("title") and not value:
                raise _bad(key, "required")
            if len(value) > (200 if key.startswith("title") else 400):
                raise _bad(key, "too long")
            out[key] = value
    if "colour" in values:
        if values["colour"] not in COLOURS:
            raise _bad("colour", ", ".join(COLOURS))
        out["colour"] = values["colour"]
    if "icon" in values:
        if values["icon"] not in ICONS:
            raise _bad("icon", ", ".join(ICONS))
        out["icon"] = values["icon"]
    if "menu" in values:
        if values["menu"] not in MenuPlace.values:
            raise _bad("menu", ", ".join(MenuPlace.values))
        out["menu"] = values["menu"]
    if "is_visible" in values:
        out["is_visible"] = bool(values["is_visible"])
    if "apply_path" in values:
        from . import sanitise

        raw = str(values["apply_path"] or "").strip()
        if raw and not sanitise.safe_href(raw):
            raise _bad("apply_path", "a web address or a path on this site")
        out["apply_path"] = raw
    return out


def _check_slug(slug: str, *, exclude: Any = None) -> str:
    import re

    slug = str(slug or "").strip()
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug) or len(slug) > 60:
        raise _bad("slug", "lower-case letters, digits and hyphens")
    if slug in {"api", "citizen", "officer", "field", "assets", "media"}:
        raise _bad("slug", "not a reserved word")
    if HomePage.objects.filter(slug=slug).exclude(pk=exclude).exists():
        raise BusinessRuleError.from_code("HOMEPAGE_SLUG_TAKEN", slug=slug)
    return slug


def create_page(*, actor: Any, slug: str, kind: str = PageKind.PAGE, **values: Any) -> HomePage:
    if kind not in (PageKind.SERVICE, PageKind.PAGE):
        raise _bad("kind", "service or page")
    with transaction.atomic():
        _lock()
        page = HomePage(
            slug=_check_slug(slug),
            kind=kind,
            position=(HomePage.objects.aggregate(m=Max("position"))["m"] or 0) + 1,
            **_page_values(values, current=None),
        )
        page.stamp(actor)
        page.save()
        _audit(actor, AuditAction.CREATE, "page", page.pk, None, _row(page))
    return page


def update_page(*, actor: Any, page: HomePage, **values: Any) -> HomePage:
    with transaction.atomic():
        _lock()
        page = HomePage.objects.select_for_update().get(pk=page.pk)
        before = _row(page)
        clean = _page_values(values, current=page)
        if "slug" in values and values["slug"] != page.slug:
            if page.kind == PageKind.HOME:
                raise _bad("slug", "the home page keeps its address")
            clean["slug"] = _check_slug(values["slug"], exclude=page.pk)
        if clean.get("is_visible") is False and page.kind == PageKind.HOME:
            raise _bad("is_visible", "the home page cannot be hidden")
        for key, value in clean.items():
            setattr(page, key, value)
        page.stamp(actor)
        page.save()
        _audit(actor, AuditAction.UPDATE, "page", page.pk, before, _row(page))
    return page


def delete_page(*, actor: Any, page: HomePage) -> None:
    """Removes a page from the draft (a published version keeps it until the next publish)."""
    if page.kind == PageKind.HOME:
        raise _bad("page", "the home page cannot be removed")
    with transaction.atomic():
        _lock()
        before = _row(page)
        pk = page.pk
        page.delete()
        _audit(actor, AuditAction.DELETE, "page", pk, before, None)


def reorder_pages(*, actor: Any, ids: list[str]) -> None:
    with transaction.atomic():
        _lock()
        pages = {str(p.pk): p for p in HomePage.objects.select_for_update()}
        if set(ids) != set(pages) or len(ids) != len(set(ids)):
            raise _bad("ids", "every page once")
        for position, pk in enumerate(ids, start=1):
            if pages[pk].position != position:
                pages[pk].position = position
                pages[pk].stamp(actor)
                pages[pk].save(update_fields=["position", "updated_by", "updated_at"])
        _audit(actor, AuditAction.UPDATE, "page_order", "pages", None, {"order": ids})


# ---------------------------------------------------------------- blocks
def _check_media_refs(block_type: str, data: dict[str, Any]) -> None:
    for media_id in block_rules.media_ids(block_type, data):
        if not HomeMedia.objects.filter(pk=media_id, is_active=True, kind=MediaKind.IMAGE).exists():
            raise _bad("media_id", "an image from the media library")


def add_block(*, actor: Any, page: HomePage, block_type: str, data: dict[str, Any]) -> HomeBlock:
    clean = block_rules.validate(block_type, data)
    with transaction.atomic():
        _lock()
        _check_media_refs(block_type, clean)
        block = HomeBlock(
            page=page,
            type=block_type,
            data=clean,
            position=(page.blocks.aggregate(m=Max("position"))["m"] or 0) + 1,
        )
        block.stamp(actor)
        block.save()
        _audit(actor, AuditAction.CREATE, "block", block.pk, None, _row(block))
    return block


def update_block(
    *, actor: Any, block: HomeBlock, data: dict[str, Any] | None = None,
    is_visible: bool | None = None,
) -> HomeBlock:  # fmt: skip
    with transaction.atomic():
        _lock()
        block = HomeBlock.objects.select_for_update().get(pk=block.pk)
        before = _row(block)
        if data is not None:
            clean = block_rules.validate(block.type, data)
            _check_media_refs(block.type, clean)
            block.data = clean
        if is_visible is not None:
            block.is_visible = bool(is_visible)
        block.stamp(actor)
        block.save()
        _audit(actor, AuditAction.UPDATE, "block", block.pk, before, _row(block))
    return block


def delete_block(*, actor: Any, block: HomeBlock) -> None:
    with transaction.atomic():
        _lock()
        before = _row(block)
        pk = block.pk
        block.delete()
        _audit(actor, AuditAction.DELETE, "block", pk, before, None)


def reorder_blocks(*, actor: Any, page: HomePage, ids: list[str]) -> None:
    with transaction.atomic():
        _lock()
        rows = {str(b.pk): b for b in HomeBlock.objects.select_for_update().filter(page=page)}
        if set(ids) != set(rows) or len(ids) != len(set(ids)):
            raise _bad("ids", "every block of the page once")
        for position, pk in enumerate(ids, start=1):
            if rows[pk].position != position:
                rows[pk].position = position
                rows[pk].stamp(actor)
                rows[pk].save(update_fields=["position", "updated_by", "updated_at"])
        _audit(actor, AuditAction.UPDATE, "block_order", page.pk, None, {"order": ids})


# ---------------------------------------------------------------- media
def _reencode(data: bytes, mime: str) -> bytes:
    """Decode and write the image again: drops metadata, rejects a file that is not really an
    image, and caps the pixel count (a decompression bomb)."""
    try:
        with Image.open(io.BytesIO(data)) as probe:
            if probe.width * probe.height > MAX_PIXELS:
                raise _media("the picture is too large")
            image = ImageOps.exif_transpose(probe)
            image.load()
    except BusinessRuleError:
        raise
    except Exception:
        raise _media("the file is not a readable picture") from None
    out = io.BytesIO()
    if mime == "image/png":
        image.save(out, format="PNG", optimize=True)
    elif mime == "image/webp":
        image.save(out, format="WEBP", quality=88)
    else:
        image.convert("RGB").save(out, format="JPEG", quality=88, optimize=True)
    return out.getvalue()


def _media(why: str) -> BusinessRuleError:
    return BusinessRuleError.from_code("HOMEPAGE_MEDIA_INVALID", why=why)


def max_media_bytes() -> int:
    return int(settings_store.get_value("HOMEPAGE_IMAGE_MAX_MB", default=5) or 5) * 1024 * 1024


def upload_media(
    *, actor: Any, uploaded_file: Any, alt_bn: str = "", alt_en: str = "", title: str = ""
) -> HomeMedia:
    """An image needs its alt text in both languages (a screen reader's only description); a PDF
    (for a notice) needs a title."""
    limit = max_media_bytes()
    if uploaded_file.size > limit:
        raise _media(f"larger than {limit // (1024 * 1024)} MB")
    data = uploaded_file.read(limit + 1)
    kind = filetype.guess(data)
    mime = kind.mime if kind else ""
    alt_bn, alt_en, title = alt_bn.strip(), alt_en.strip(), title.strip()
    if mime in IMAGE_TYPES:
        if not alt_bn or not alt_en:
            raise _media("the alternative text is needed in Bangla and in English")
        data = _reencode(data, mime)
        media_kind = MediaKind.IMAGE
    elif mime == "application/pdf":
        if not title:
            raise _media("a PDF needs a title")
        media_kind = MediaKind.DOCUMENT
    else:
        raise _media("only PNG, JPG, WebP and PDF files")
    with transaction.atomic():
        _lock()
        stored = files.upload(
            actor=actor,
            uploaded_file=SimpleUploadedFile(uploaded_file.name or "file", data),
            purpose=FilePurpose.OTHER,
            app="homepage",
        )
        media = HomeMedia(
            file=stored,
            kind=media_kind,
            title=title[:200],
            alt_bn=alt_bn[:300],
            alt_en=alt_en[:300],
        )
        media.stamp(actor)
        media.save()
        _audit(actor, AuditAction.CREATE, "media", media.pk, None, _row(media))
    return media


def update_media(*, actor: Any, media: HomeMedia, **values: Any) -> HomeMedia:
    with transaction.atomic():
        _lock()
        before = _row(media)
        for key in ("alt_bn", "alt_en", "title"):
            if key in values:
                setattr(media, key, str(values[key] or "").strip())
        if media.kind == MediaKind.IMAGE and not (media.alt_bn and media.alt_en):
            raise _media("the alternative text is needed in Bangla and in English")
        media.stamp(actor)
        media.save()
        _audit(actor, AuditAction.UPDATE, "media", media.pk, before, _row(media))
    return media


def remove_media(*, actor: Any, media: HomeMedia) -> None:
    """Switches a file off (history is never deleted). Refused while the draft or the live
    version still uses it."""
    with transaction.atomic():
        _lock()
        if selectors.media_in_use(str(media.pk)):
            raise BusinessRuleError.from_code("HOMEPAGE_MEDIA_IN_USE")
        before = _row(media)
        media.is_active = False
        media.stamp(actor)
        media.save()
        _audit(actor, AuditAction.UPDATE, "media", media.pk, before, _row(media))


def set_site(*, actor: Any, logo_id: str | None, hero_id: str | None) -> HomeSite:
    def pick(media_id: str | None) -> HomeMedia | None:
        if not media_id:
            return None
        found = HomeMedia.objects.filter(pk=media_id, is_active=True, kind=MediaKind.IMAGE).first()
        if found is None:
            raise _bad("media", "an image from the media library")
        return found

    with transaction.atomic():
        _lock()
        site = HomeSite.objects.select_for_update().first() or HomeSite()
        before = _row(site) if site.pk and not site._state.adding else None
        site.logo, site.hero = pick(logo_id), pick(hero_id)
        site.stamp(actor)
        site.save()
        _audit(actor, AuditAction.UPDATE, "site", site.pk, before, _row(site))
    return site


# ---------------------------------------------------------------- notices
def _notice_values(values: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key in ("title_bn", "title_en"):
        if key in values:
            value = str(values[key] or "").strip()
            if not value or len(value) > 300:
                raise _bad(key, "required, at most 300 characters")
            out[key] = value
    for key in ("on_date", "publish_from", "publish_until"):
        if key in values:
            out[key] = values[key] or None
    for key in ("is_visible", "is_new"):
        if key in values:
            out[key] = bool(values[key])
    if "media_id" in values:
        media_id = values["media_id"]
        if media_id:
            media = HomeMedia.objects.filter(
                pk=media_id, is_active=True, kind=MediaKind.DOCUMENT
            ).first()
            if media is None:
                raise _bad("media_id", "a PDF from the media library")
            out["media"] = media
        else:
            out["media"] = None
    start, end = out.get("publish_from"), out.get("publish_until")
    if start and end and end < start:
        raise _bad("publish_until", "not before the start")
    return out


def create_notice(*, actor: Any, **values: Any) -> HomeNotice:
    clean = _notice_values(values)
    if not clean.get("on_date") or not clean.get("title_bn") or not clean.get("title_en"):
        raise _bad("notice", "a date and a title in both languages")
    with transaction.atomic():
        _lock()
        notice = HomeNotice(**clean)
        notice.stamp(actor)
        notice.save()
        _audit(actor, AuditAction.CREATE, "notice", notice.pk, None, _row(notice))
    return notice


def update_notice(*, actor: Any, notice: HomeNotice, **values: Any) -> HomeNotice:
    clean = _notice_values(values)
    with transaction.atomic():
        _lock()
        before = _row(notice)
        for key, value in clean.items():
            setattr(notice, key, value)
        if (
            notice.publish_from
            and notice.publish_until
            and (notice.publish_until < notice.publish_from)
        ):
            raise _bad("publish_until", "not before the start")
        notice.stamp(actor)
        notice.save()
        _audit(actor, AuditAction.UPDATE, "notice", notice.pk, before, _row(notice))
    return notice


def delete_notice(*, actor: Any, notice: HomeNotice) -> None:
    with transaction.atomic():
        _lock()
        before = _row(notice)
        pk = notice.pk
        notice.delete()
        _audit(actor, AuditAction.DELETE, "notice", pk, before, None)


# ---------------------------------------------------------------- versions
def publish(*, actor: Any, note: str = "") -> HomeVersion:
    """Freeze the draft as the next version. Refused when it equals the live version."""
    with transaction.atomic():
        _lock()
        if not selectors.has_unpublished_changes():
            raise BusinessRuleError.from_code("HOMEPAGE_NOTHING_TO_PUBLISH")
        top = HomeVersion.objects.aggregate(m=Max("version"))["m"] or 0
        row = HomeVersion(
            version=top + 1,
            snapshot=selectors.working_snapshot(),
            note=note.strip()[:300],
            published_by=actor,
            published_at=timezone.now(),
        )
        row.stamp(actor)
        row.save()
        _audit(
            actor, AuditAction.CONFIG_CHANGE, "version", row.pk, {"version": top},
            {"version": row.version, "note": row.note},
        )  # fmt: skip
        selectors.invalidate()
        transaction.on_commit(selectors.invalidate)  # again, so a reader in between cannot keep it
    return row


def restore(*, actor: Any, version: int) -> int:
    """Copy an earlier version back into the draft (nothing goes live until it is published).
    Pages are matched by their address; pages and blocks not in that version are removed from the
    draft. Returns the number of pages restored."""
    row = HomeVersion.objects.filter(version=version).first()
    if row is None:
        raise BusinessRuleError.from_code("HOMEPAGE_VERSION_UNKNOWN", version=version)
    snap = row.snapshot
    with transaction.atomic():
        _lock()
        existing = {p.slug: p for p in HomePage.objects.select_for_update()}
        keep: set[str] = set()
        for position, p in enumerate(snap["pages"], start=1):
            page = existing.get(p["slug"]) or HomePage(slug=p["slug"])
            page.kind, page.position = p["kind"], position
            page.title_bn, page.title_en = p["title_bn"], p["title_en"]
            page.summary_bn, page.summary_en = p.get("summary_bn", ""), p.get("summary_en", "")
            page.colour, page.icon, page.menu = p["colour"], p["icon"], p["menu"]
            page.is_visible, page.apply_path = p["visible"], p.get("apply_path", "")
            page.stamp(actor)
            page.save()
            keep.add(page.slug)
            page.blocks.all().delete()
            for order, b in enumerate(p["blocks"], start=1):
                block = HomeBlock(
                    page=page, type=b["type"], data=b["data"], position=order,
                    is_visible=b["visible"],
                )  # fmt: skip
                block.stamp(actor)
                block.save()
        for slug, page in existing.items():
            if slug not in keep and page.kind != PageKind.HOME:
                page.delete()
        HomeNotice.objects.all().delete()
        live_media = {str(m.pk): m for m in HomeMedia.objects.all()}
        for n in snap["notices"]:
            media = live_media.get(n["media_id"]) if n.get("media_id") else None
            notice = HomeNotice(
                on_date=n["date"], title_bn=n["title_bn"], title_en=n["title_en"], media=media,
                publish_from=n["from"] or None, publish_until=n["until"] or None,
                is_visible=n["visible"], is_new=n["is_new"],
            )  # fmt: skip
            notice.stamp(actor)
            notice.save()
        site = HomeSite.objects.first() or HomeSite()
        site.logo = live_media.get(snap["site"].get("logo") or "")
        site.hero = live_media.get(snap["site"].get("hero") or "")
        site.stamp(actor)
        site.save()
        _audit(actor, AuditAction.CONFIG_CHANGE, "restore", row.pk, None, {"from_version": version})
    return len(snap["pages"])


# ---------------------------------------------------------------- preview
def preview_token(*, actor: Any) -> str:
    """A signed, short-lived token that makes the public site show the draft."""
    return signing.dumps({"u": str(actor.pk)}, salt=PREVIEW_SALT)


def check_preview(token: str) -> bool:
    try:
        signing.loads(token, salt=PREVIEW_SALT, max_age=PREVIEW_MAX_AGE)
    except signing.BadSignature:
        return False
    return True
