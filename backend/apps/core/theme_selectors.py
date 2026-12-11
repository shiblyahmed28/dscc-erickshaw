"""Reads of the UI styles' looks (X12.2)."""

import hashlib
import logging
from typing import Any

from django.core.cache import cache

from . import theme_services, theme_tokens
from .exceptions import BusinessRuleError
from .models import AppearanceTheme

logger = logging.getLogger(__name__)
CSS_TTL = 60  # seconds: invalidation does the work, this only bounds a reader that raced a publish

Status = AppearanceTheme.Status


def published(style: str) -> AppearanceTheme | None:
    return AppearanceTheme.objects.filter(style=style, status=Status.PUBLISHED).first()


def draft_of(actor: Any, style: str) -> AppearanceTheme | None:
    return AppearanceTheme.objects.filter(
        style=style, status=Status.DRAFT, created_by=actor
    ).first()


def history(style: str) -> list[AppearanceTheme]:
    return list(
        AppearanceTheme.objects.filter(style=style, status__in=[Status.PUBLISHED, Status.ARCHIVED])
        .select_related("published_by")
        .order_by("-version")
    )


def published_fonts() -> dict[str, list[str]]:
    """Per style, the fonts its published look names (loaded on top of the style's own)."""
    out: dict[str, list[str]] = {s: [] for s in theme_tokens.STYLES}
    for row in AppearanceTheme.objects.filter(status=Status.PUBLISHED):
        try:
            out[row.style] = theme_tokens.fonts_used(theme_tokens.validate(row.style, row.tokens))
        except BusinessRuleError:
            logger.error("appearance: published look %s of %s is not valid", row.pk, row.style)
    return out


def css_bundle() -> tuple[str, str]:
    """The CSS of every published look and its ETag; cached until the next publish."""
    cached = cache.get(theme_services.CSS_CACHE_KEY)
    if cached:
        return cached
    rows = {r.style: r for r in AppearanceTheme.objects.filter(status=Status.PUBLISHED)}
    parts = []
    for style in theme_tokens.STYLES:
        if style not in rows:
            continue
        try:  # an unreadable row (token renamed in a release) must not take every page's CSS down
            parts.append(
                theme_tokens.render_css(style, rows[style].tokens, note=f" v{rows[style].version}")
            )
        except BusinessRuleError:
            logger.error("appearance: published look %s of %s is not valid", rows[style].pk, style)
    css = "".join(parts)
    etag = '"' + hashlib.sha256(css.encode()).hexdigest()[:20] + '"'
    cache.set(theme_services.CSS_CACHE_KEY, (css, etag), CSS_TTL)
    return css, etag


def draft_css(draft: AppearanceTheme) -> str:
    return theme_tokens.render_css(draft.style, draft.tokens, note=" draft")
