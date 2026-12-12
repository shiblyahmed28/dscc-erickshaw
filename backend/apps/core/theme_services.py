"""Drafts, publishing and history of the UI styles' looks (X12.2). Writes only; reads are in
``theme_selectors``. Every save and publish is audited with the old and the new tokens."""

from typing import Any

from django.core.cache import cache
from django.db import connection, transaction
from django.db.models import Max
from django.utils import timezone

from . import audit, theme_tokens
from .enums import AuditAction
from .exceptions import BusinessRuleError
from .models import AppearanceTheme

CSS_CACHE_KEY = "appearance-css"
Status = AppearanceTheme.Status
ENTITY = "core.appearance_theme"


def _serialise(style: str) -> None:
    """One writer at a time per style (two administrators, or two tabs of one): the row locks below
    cannot see a row that does not exist yet."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [f"appearance:{style}"])


def _check_style(style: str) -> None:
    if style not in theme_tokens.STYLES:
        raise BusinessRuleError.from_code(
            "THEME_INVALID", name="style", why="classic, nothi or poth"
        )


def save_draft(
    *, actor: Any, style: str, tokens: Any, based_on: int | None = None, restored: bool = False
) -> AppearanceTheme:
    """Keep ``tokens`` as the actor's draft of ``style`` (one draft per administrator and style)."""
    _check_style(style)
    full = theme_tokens.validate(style, tokens)
    with transaction.atomic():
        _serialise(style)
        draft = (
            AppearanceTheme.objects.select_for_update()
            .filter(style=style, status=Status.DRAFT, created_by=actor)
            .first()
        )
        before = theme_tokens.read_stored(style, draft.tokens) if draft else None
        if draft is None:
            draft = AppearanceTheme(style=style, status=Status.DRAFT)
        draft.tokens = theme_tokens.compact(style, full)
        draft.based_on_version = based_on
        draft.stamp(actor)
        draft.save()
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity=ENTITY,
            entity_id=draft.pk,
            before={"style": style, "status": "DRAFT", "tokens": before},
            after={
                "style": style,
                "status": "DRAFT",
                "tokens": full,
                **({"restored_from_version": based_on} if restored else {}),
            },
        )
    return draft


def publish(*, actor: Any, style: str) -> AppearanceTheme:
    """Make the actor's draft the published look of ``style``. Refused when any pair of colours
    falls below its minimum contrast (``THEME_CONTRAST``; this is the gate, the screen only mirrors
    it). The version it replaces is archived."""
    _check_style(style)
    with transaction.atomic():
        _serialise(style)
        draft = (
            AppearanceTheme.objects.select_for_update()
            .filter(style=style, status=Status.DRAFT, created_by=actor)
            .first()
        )
        if draft is None:
            raise BusinessRuleError.from_code("THEME_NO_DRAFT")
        tokens = theme_tokens.validate(style, draft.tokens)
        failing = [r for r in theme_tokens.contrast_report(style, tokens) if not r["ok"]]
        if failing:
            raise BusinessRuleError.from_code(
                "THEME_CONTRAST", count=len(failing), data={"failing": failing}
            )
        current = (
            AppearanceTheme.objects.select_for_update()
            .filter(style=style, status=Status.PUBLISHED)
            .first()
        )
        top = AppearanceTheme.objects.filter(style=style).aggregate(m=Max("version"))["m"] or 0
        if current is not None:
            current.status = Status.ARCHIVED
            current.stamp(actor)
            current.save()
        draft.tokens = theme_tokens.compact(style, tokens)
        draft.status = Status.PUBLISHED
        draft.version = top + 1
        draft.published_by = actor
        draft.published_at = timezone.now()
        draft.stamp(actor)
        draft.save()
        audit.record(
            actor=actor,
            action=AuditAction.CONFIG_CHANGE,
            entity=ENTITY,
            entity_id=draft.pk,
            before={
                "style": style,
                "version": current.version if current else None,
                "tokens": theme_tokens.read_stored(style, current.tokens)
                if current
                else theme_tokens.DEFAULTS[style],
            },
            after={"style": style, "version": draft.version, "tokens": tokens},
        )
        invalidate_css()  # and again once committed, so a reader in between cannot keep the old one
        transaction.on_commit(invalidate_css)
    return draft


def restore(*, actor: Any, style: str, version: int) -> AppearanceTheme:
    """A new draft of the actor from an earlier published version (nothing goes live)."""
    _check_style(style)
    row = AppearanceTheme.objects.filter(
        style=style, version=version, status__in=[Status.PUBLISHED, Status.ARCHIVED]
    ).first()
    if row is None:
        raise BusinessRuleError.from_code("THEME_VERSION_UNKNOWN", version=version)
    return save_draft(actor=actor, style=style, tokens=row.tokens, based_on=version, restored=True)


def invalidate_css() -> None:
    cache.delete(CSS_CACHE_KEY)
