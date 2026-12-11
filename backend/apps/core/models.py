"""Framework: base models, rules, calendar, numbering, files, audit, error envelope."""

import datetime
import uuid
from typing import Any

from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from .enums import ActorType, AuditAction, FilePurpose


class BaseModel(models.Model):
    """UUID primary key, timestamps and actor stamps (AGENTS.md §6, DATABASE.md §1).

    Services call ``obj.stamp(actor)`` before ``save()``: there is no thread-local magic, so who
    changed what is always visible in the code that did it.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        editable=False,
        on_delete=models.PROTECT,
        related_name="+",
    )
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        editable=False,
        on_delete=models.PROTECT,
        related_name="+",
    )

    class Meta:
        abstract = True

    def stamp(self, actor: Any) -> None:
        """Record the acting user: ``created_by`` on first save, ``updated_by`` always."""
        if actor is None:
            return
        if self._state.adding and self.created_by_id is None:
            self.created_by = actor
        self.updated_by = actor


class MasterModel(BaseModel):
    """Reference data: never hard-deleted, switched off with ``is_active`` (AGENTS.md §5.6)."""

    is_active = models.BooleanField(default=True)

    class Meta:
        abstract = True


class RegulatoryRule(BaseModel):
    """One effective-dated version of a regulated value (DATABASE.md §3, ADR-006).

    Code never hard-codes fees, limits, validity years or deadlines: it reads them with
    ``apps.core.rules.get(code, on=date)``. Versions of one code must not overlap; PostgreSQL
    enforces that with an exclusion constraint (migration 0003).
    """

    code = models.CharField(max_length=64)
    value = models.JSONField()
    description_bn = models.TextField(blank=True)
    description_en = models.TextField(blank=True)
    gazette_ref = models.CharField(max_length=120, blank=True)
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)

    class Meta:
        db_table = "core_regulatory_rule"
        ordering = ["code", "effective_from"]
        constraints = [
            models.CheckConstraint(
                condition=Q(effective_to__isnull=True) | Q(effective_to__gt=F("effective_from")),
                name="core_rule_period_valid",
            ),
        ]
        indexes = [models.Index(fields=["code", "effective_from"], name="core_rule_code_from_idx")]

    def __str__(self) -> str:
        until = self.effective_to or "…"
        return f"{self.code} [{self.effective_from} → {until})"

    def save(self, *args: Any, **kwargs: Any) -> None:
        from .rule_schemas import validate_rule_value  # local import: schemas import messages

        validate_rule_value(self.code, self.value)  # unknown code / bad value -> BusinessRuleError
        super().save(*args, **kwargs)


SETTING_BASE_DATE = datetime.date(2026, 1, 1)  # the first version of every setting starts here


class SettingOwner(models.TextChoices):
    """Which master-settings area a setting belongs to (REVISION_W §7, ADR-W-008)."""

    DSCC = "DSCC", "DSCC"
    POLICE = "POLICE", "Police"
    SYSTEM = "SYSTEM", "System"


class Setting(BaseModel):
    """A non-regulated configuration value, versioned by date (W1.2, ADR-W-008).

    Every change closes the version in effect and opens a new one (see ``core.versioning``), so
    ``code`` repeats and ``[effective_from, effective_to)`` never overlaps (exclusion constraint,
    migration 0011). Read with ``core.settings_store``; the registry in
    ``core.settings_registry`` defines the keys, types, defaults and who may change them. Regulated
    values (fees, limits, deadlines) stay in ``core_regulatory_rule``.
    """

    group = models.CharField(max_length=40)
    code = models.CharField(max_length=64)
    value = models.JSONField(default=dict, blank=True)
    owner_org = models.CharField(
        max_length=8, choices=SettingOwner.choices, default=SettingOwner.DSCC
    )
    effective_from = models.DateField(default=SETTING_BASE_DATE)
    effective_to = models.DateField(null=True, blank=True)
    reason = models.TextField(blank=True)

    class Meta:
        db_table = "core_setting"
        ordering = ["group", "code", "effective_from"]
        constraints = [
            models.UniqueConstraint(
                fields=["code", "effective_from"], name="core_setting_start_uniq"
            ),
            models.CheckConstraint(
                condition=Q(effective_to__isnull=True) | Q(effective_to__gt=F("effective_from")),
                name="core_setting_period_valid",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.code} [{self.effective_from}]"


class WorkingDay(models.Model):
    """An exception to the default weekly rule: a holiday or a special working day.

    Only dates that differ from the default rule (Friday and Saturday off) get a row
    (DATABASE.md §3, ADR-015). Past dates change only by a super admin with a reason (P1.4).
    """

    date = models.DateField(primary_key=True)
    is_working_day = models.BooleanField()
    note_bn = models.CharField(max_length=200, blank=True)
    note_en = models.CharField(max_length=200, blank=True)

    class Meta:
        db_table = "core_working_day"
        ordering = ["date"]

    def __str__(self) -> str:
        return f"{self.date} {'working' if self.is_working_day else 'off'}"


class NumberSequence(models.Model):
    """Counter behind one number series (e.g. ``APP-2026``); use ``numbering.next_number``."""

    key = models.CharField(max_length=64, primary_key=True)
    next_value = models.BigIntegerField(default=1)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "core_number_sequence"

    def __str__(self) -> str:
        return f"{self.key} -> {self.next_value}"


class File(BaseModel):
    """An uploaded or generated file stored privately in MinIO (docs/ARCHITECTURE.md §7).

    The object lives at ``<app>/<yyyy>/<mm>/<uuid>.<ext>`` in the bucket; users only ever receive
    short-lived presigned links created after an access check (``files.can_access``).
    """

    bucket = models.CharField(max_length=100)
    object_key = models.CharField(max_length=255, unique=True)
    original_name = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=100)
    size_bytes = models.BigIntegerField()
    sha256 = models.CharField(max_length=64, db_index=True)
    purpose = models.CharField(max_length=20, choices=FilePurpose.choices)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )

    class Meta:
        db_table = "core_file"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.original_name} ({self.sha256[:8]})"


class AppendOnlyError(RuntimeError):
    """The audit log is append-only: rows are never changed or removed."""


class AuditLogQuerySet(models.QuerySet["AuditLog"]):
    def update(self, **kwargs: Any) -> int:
        raise AppendOnlyError("core_audit_log is append-only")

    def delete(self) -> tuple[int, dict[str, int]]:
        raise AppendOnlyError("core_audit_log is append-only")

    def bulk_update(self, *args: Any, **kwargs: Any) -> int:
        raise AppendOnlyError("core_audit_log is append-only")


class AuditLog(models.Model):
    """Append-only record of who did what (DATABASE.md §3, docs/SECURITY.md §5).

    ``before``/``after`` are snapshots with secrets redacted (``audit.SECRET_KEYS``); personal data
    is kept in full (ADR-X01), but a NID only encrypted (``nid_sealed``). The runtime database
    role also loses UPDATE/DELETE on it in P7.1; the guards here protect the ORM paths now.
    """

    id = models.BigAutoField(primary_key=True)
    at = models.DateTimeField(default=timezone.now)
    actor_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    actor_type = models.CharField(max_length=10, choices=ActorType.choices)
    action = models.CharField(max_length=20, choices=AuditAction.choices)
    entity = models.CharField(max_length=64)
    entity_id = models.CharField(max_length=64)
    before = models.JSONField(null=True, blank=True)
    after = models.JSONField(null=True, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    # not a uuid column: the request id may be any short id the client or Nginx supplied
    request_id = models.CharField(max_length=64, blank=True)

    objects = AuditLogQuerySet.as_manager()

    class Meta:
        db_table = "core_audit_log"
        ordering = ["-at", "-id"]
        indexes = [
            models.Index(fields=["entity", "entity_id"], name="core_audit_entity_idx"),
            models.Index(fields=["actor_user", "at"], name="core_audit_actor_at_idx"),
            models.Index(fields=["at"], name="core_audit_at_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.at:%Y-%m-%d %H:%M:%S} {self.action} {self.entity}#{self.entity_id}"

    def save(self, *args: Any, **kwargs: Any) -> None:
        if not self._state.adding:
            raise AppendOnlyError("core_audit_log rows cannot be changed")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise AppendOnlyError("core_audit_log rows cannot be deleted")


class EventLog(models.Model):
    """One row per domain event (``core.events.emit``): what happened, to what, when. Written in the
    caller's transaction, so a rolled-back change leaves no event behind."""

    id = models.BigAutoField(primary_key=True)
    code = models.CharField(max_length=60, db_index=True)
    payload = models.JSONField(default=dict, blank=True)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-at", "-id"]

    def __str__(self) -> str:
        return f"{self.code} #{self.pk}"


class AppearanceTheme(BaseModel):
    """The look of one UI style (X12.2): the tokens an administrator set, as a draft, the one
    published version, or an earlier published version. History is never deleted: publishing
    archives the version it replaces; "restore" copies an old version into a new draft."""

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        PUBLISHED = "PUBLISHED", "Published"
        ARCHIVED = "ARCHIVED", "Archived"

    style = models.CharField(max_length=10)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    # numbered when published (1, 2, ...) per style; a draft has none
    version = models.PositiveIntegerField(null=True, blank=True)
    # every editable token, checked by ``core.theme_tokens.validate``
    tokens = models.JSONField()
    based_on_version = models.PositiveIntegerField(null=True, blank=True)
    published_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "core_appearance_theme"
        constraints = [
            models.UniqueConstraint(
                fields=["style"],
                condition=Q(status="PUBLISHED"),
                name="core_appearance_one_published_per_style",
            ),
            models.UniqueConstraint(
                fields=["style", "created_by"],
                condition=Q(status="DRAFT"),
                name="core_appearance_one_draft_per_author",
            ),
            models.UniqueConstraint(
                fields=["style", "version"],
                condition=Q(version__isnull=False),
                name="core_appearance_version_unique",
            ),
        ]
        indexes = [models.Index(fields=["style", "status"])]

    def __str__(self) -> str:
        return f"{self.style} {self.status} v{self.version or '-'}"
