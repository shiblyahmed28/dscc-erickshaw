"""Plain dictionaries for the officer API (X10.8): the draft rows as the editor needs them."""

from typing import Any

from .models import HomeBlock, HomeMedia, HomeNotice, HomePage, HomeSite, HomeVersion


def block_dict(b: HomeBlock) -> dict[str, Any]:
    return {
        "id": str(b.pk),
        "page": str(b.page_id),
        "type": b.type,
        "data": b.data,
        "position": b.position,
        "is_visible": b.is_visible,
    }


def page_dict(p: HomePage, *, with_blocks: bool = True) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": str(p.pk),
        "slug": p.slug,
        "kind": p.kind,
        "title_bn": p.title_bn,
        "title_en": p.title_en,
        "summary_bn": p.summary_bn,
        "summary_en": p.summary_en,
        "colour": p.colour,
        "icon": p.icon,
        "menu": p.menu,
        "position": p.position,
        "is_visible": p.is_visible,
        "apply_path": p.apply_path,
    }
    if with_blocks:
        out["blocks"] = [block_dict(b) for b in p.blocks.all()]
    return out


def media_dict(m: HomeMedia) -> dict[str, Any]:
    return {
        "id": str(m.pk),
        "kind": m.kind,
        "title": m.title,
        "alt_bn": m.alt_bn,
        "alt_en": m.alt_en,
        "mime": m.file.mime_type,
        "size_bytes": m.file.size_bytes,
        "is_active": m.is_active,
        "created_at": m.created_at,
    }


def notice_dict(n: HomeNotice) -> dict[str, Any]:
    return {
        "id": str(n.pk),
        "on_date": n.on_date,
        "title_bn": n.title_bn,
        "title_en": n.title_en,
        "media_id": str(n.media_id) if n.media_id else None,
        "publish_from": n.publish_from,
        "publish_until": n.publish_until,
        "is_visible": n.is_visible,
        "is_new": n.is_new,
    }


def site_dict(site: HomeSite | None) -> dict[str, Any]:
    return {
        "logo_id": str(site.logo_id) if site and site.logo_id else None,
        "hero_id": str(site.hero_id) if site and site.hero_id else None,
    }


def version_dict(v: HomeVersion) -> dict[str, Any]:
    return {
        "version": v.version,
        "note": v.note,
        "published_at": v.published_at,
        "published_by": v.published_by.full_name_en if v.published_by else None,
        "pages": len(v.snapshot.get("pages", [])),
    }
