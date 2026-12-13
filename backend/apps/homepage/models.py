"""The homepage's working copy (the draft) and its published versions (X10.8, ADR-X119).

The tables ``HomePage``, ``HomeBlock``, ``HomeNotice``, ``HomeMedia`` and ``HomeSite`` are the draft
every administrator edits together. Publishing freezes them as one ``HomeVersion`` (a JSON
snapshot); the public site only ever reads the latest version, so an edit is invisible until it is
published. A version is never changed or deleted (rule 6); working rows may be removed, their
history lives in the versions and the audit log.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.models import BaseModel

from .enums import BlockType, MediaKind, MenuPlace, PageKind


class HomeMedia(BaseModel):
    """An image or a PDF in the media library. The bytes are a ``core.File``; the public site gets
    them from ``/api/v1/public/homepage/media/<id>/`` (only files listed here are served)."""

    file = models.ForeignKey("core.File", on_delete=models.PROTECT, related_name="+")
    kind = models.CharField(max_length=10, choices=MediaKind.choices, default=MediaKind.IMAGE)
    title = models.CharField(max_length=200, blank=True)
    alt_bn = models.CharField(max_length=300, blank=True)
    alt_en = models.CharField(max_length=300, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "homepage_media"
        ordering = ["-created_at"]


class HomePage(BaseModel):
    slug = models.SlugField(max_length=60, unique=True)
    kind = models.CharField(max_length=10, choices=PageKind.choices, default=PageKind.PAGE)
    title_bn = models.CharField(max_length=200)
    title_en = models.CharField(max_length=200)
    summary_bn = models.CharField(max_length=400, blank=True)
    summary_en = models.CharField(max_length=400, blank=True)
    colour = models.CharField(max_length=10, default="green")
    icon = models.CharField(max_length=20, default="info")
    menu = models.CharField(max_length=10, choices=MenuPlace.choices, default=MenuPlace.TOP)
    position = models.PositiveIntegerField(default=0)
    is_visible = models.BooleanField(default=True)
    # where the sticky "start application" button goes (a path under the citizen portal)
    apply_path = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = "homepage_page"
        ordering = ["position", "slug"]
        constraints = [
            models.UniqueConstraint(
                fields=["kind"], condition=Q(kind="HOME"), name="homepage_one_home_page"
            )
        ]


class HomeBlock(BaseModel):
    page = models.ForeignKey(HomePage, on_delete=models.CASCADE, related_name="blocks")
    type = models.CharField(max_length=20, choices=BlockType.choices)
    # validated per type by ``blocks.validate``; never trusted raw
    data = models.JSONField(default=dict)
    position = models.PositiveIntegerField(default=0)
    is_visible = models.BooleanField(default=True)

    class Meta:
        db_table = "homepage_block"
        ordering = ["page_id", "position", "created_at"]


class HomeNotice(BaseModel):
    on_date = models.DateField()
    title_bn = models.CharField(max_length=300)
    title_en = models.CharField(max_length=300)
    media = models.ForeignKey(
        HomeMedia, null=True, blank=True, on_delete=models.PROTECT, related_name="notices"
    )
    publish_from = models.DateField(null=True, blank=True)
    publish_until = models.DateField(null=True, blank=True)
    is_visible = models.BooleanField(default=True)
    is_new = models.BooleanField(default=False)

    class Meta:
        db_table = "homepage_notice"
        ordering = ["-on_date", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(publish_until__isnull=True)
                | Q(publish_from__isnull=True)
                | Q(publish_until__gte=models.F("publish_from")),
                name="homepage_notice_window_valid",
            )
        ]


class HomeSite(BaseModel):
    """One row: the logo and the hero photo, chosen from the media library."""

    logo = models.ForeignKey(
        HomeMedia, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    hero = models.ForeignKey(
        HomeMedia, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        db_table = "homepage_site"


class HomeVersion(BaseModel):
    """One published version: the whole content frozen as JSON (never edited, never deleted)."""

    version = models.PositiveIntegerField(unique=True)
    snapshot = models.JSONField()
    note = models.CharField(max_length=300, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="+"
    )
    published_at = models.DateTimeField()
    restored_from = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        db_table = "homepage_version"
        ordering = ["-version"]
