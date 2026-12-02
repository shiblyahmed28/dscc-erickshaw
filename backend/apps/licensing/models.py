"""One licence record for every module (X3.1, REVISION_X §7).

A ``Licence`` is held by a person and/or an organisation (the manufacturer company for the
MANUFACTURER and MODEL kinds) and may be about a *subject* (an approved model, a garage, a charging
point) through a generic link. Its number comes from the setting ``LICENCE_NUMBER_PATTERN_<KIND>``
and its validity from ``LICENCE_VALIDITY_<KIND>``. A MODEL licence has a quota and a parent
MANUFACTURER licence; its validity follows the parent's. History is never deleted: every change of
status, validity or quota writes a ``LicenceEvent`` (and an audit row).
"""

from django.contrib.contenttypes.fields import GenericForeignKey
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.core.models import BaseModel

from .enums import HOLDING_STATUSES, LicenceEventType, LicenceKind, LicenceStatus

_ORG_KINDS = [LicenceKind.MANUFACTURER, LicenceKind.MODEL]
_HOLDING = list(HOLDING_STATUSES)


class Licence(BaseModel):
    kind = models.CharField(max_length=12, choices=LicenceKind.choices)
    licence_no = models.CharField(max_length=60, unique=True)
    holder_person = models.ForeignKey(
        "person.Person", null=True, blank=True, on_delete=models.PROTECT, related_name="licences"
    )
    organisation = models.ForeignKey(
        "iam.Organisation",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="licences",
    )
    subject_type = models.ForeignKey(
        "contenttypes.ContentType",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="+",
    )
    subject_id = models.UUIDField(null=True, blank=True)
    subject = GenericForeignKey("subject_type", "subject_id")
    # where the licensed premises are (garage, charging point); filters and zone scope use it
    ward = models.ForeignKey(
        "geo.Ward", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    status = models.CharField(
        max_length=10, choices=LicenceStatus.choices, default=LicenceStatus.ACTIVE
    )
    status_reason = models.CharField(max_length=300, blank=True)
    status_changed_at = models.DateTimeField(null=True, blank=True)
    issued_at = models.DateTimeField(default=timezone.now)
    valid_from = models.DateField()
    # empty only for a MODEL licence: it is valid while its parent MANUFACTURER licence is
    valid_until = models.DateField(null=True, blank=True)
    issued_by = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    quota_total = models.PositiveIntegerField(null=True, blank=True)
    quota_used = models.PositiveIntegerField(default=0)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="children"
    )
    source_application = models.ForeignKey(
        "workflow.Application",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="licences",
    )
    pdf_file = models.ForeignKey(
        "core.File", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        db_table = "licensing_licence"
        ordering = ["-issued_at"]
        indexes = [
            models.Index(fields=["kind", "status"], name="licensing_kind_status_idx"),
            models.Index(fields=["valid_until"], name="licensing_valid_until_idx"),
            models.Index(fields=["subject_type", "subject_id"], name="licensing_subject_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(holder_person__isnull=False) | Q(organisation__isnull=False),
                name="licensing_has_holder",
            ),
            models.CheckConstraint(
                condition=~Q(kind__in=_ORG_KINDS) | Q(organisation__isnull=False),
                name="licensing_org_kinds_have_organisation",
            ),
            models.CheckConstraint(
                condition=Q(kind__in=_ORG_KINDS) | Q(holder_person__isnull=False),
                name="licensing_person_kinds_have_person",
            ),
            models.CheckConstraint(
                condition=Q(valid_until__isnull=False) | Q(kind=LicenceKind.MODEL),
                name="licensing_valid_until_unless_model",
            ),
            models.CheckConstraint(
                condition=Q(valid_until__isnull=True) | Q(valid_until__gte=F("valid_from")),
                name="licensing_valid_range",
            ),
            models.CheckConstraint(
                condition=Q(kind=LicenceKind.MODEL) | Q(quota_total__isnull=True, quota_used=0),
                name="licensing_quota_only_model",
            ),
            models.CheckConstraint(
                condition=Q(quota_total__isnull=True) | Q(quota_used__lte=F("quota_total")),
                name="licensing_quota_not_over",
            ),
            models.CheckConstraint(
                condition=~Q(kind=LicenceKind.MODEL) | Q(parent__isnull=False),
                name="licensing_model_has_parent",
            ),
            models.CheckConstraint(
                condition=Q(subject_type__isnull=True, subject_id__isnull=True)
                | Q(subject_type__isnull=False, subject_id__isnull=False),
                name="licensing_subject_pair",
            ),
            # one live company licence per organisation, one live licence per subject and kind
            models.UniqueConstraint(
                fields=["organisation"],
                condition=Q(kind=LicenceKind.MANUFACTURER, status__in=_HOLDING),
                name="licensing_one_live_manufacturer_per_org",
            ),
            models.UniqueConstraint(
                fields=["kind", "subject_type", "subject_id"],
                condition=Q(status__in=_HOLDING, subject_id__isnull=False),
                name="licensing_one_live_per_subject",
            ),
        ]

    def __str__(self) -> str:
        return self.licence_no


class LicenceEvent(BaseModel):
    """What happened to a licence: issued, suspended, reinstated, cancelled, expired, quota used,
    a reminder sent. ``dedupe_key`` makes a job's write happen once (a reminder per day count)."""

    licence = models.ForeignKey(Licence, on_delete=models.PROTECT, related_name="events")
    type = models.CharField(max_length=12, choices=LicenceEventType.choices)
    actor = models.ForeignKey(
        "iam.User", null=True, blank=True, on_delete=models.PROTECT, related_name="+"
    )
    reason = models.CharField(max_length=300, blank=True)
    data = models.JSONField(default=dict, blank=True)
    at = models.DateTimeField(default=timezone.now)
    dedupe_key = models.CharField(max_length=120, null=True, blank=True, unique=True)

    class Meta:
        db_table = "licensing_licence_event"
        ordering = ["-at", "-created_at"]
        indexes = [models.Index(fields=["licence", "type"], name="licensing_event_type_idx")]

    def __str__(self) -> str:
        return f"{self.licence_id} {self.type}"
