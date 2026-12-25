"""Licensing API shapes (X3.1). Staff see the holder in full (no masking, ADR-X01); the citizen
shape carries only what is on the citizen's own licence."""

from typing import Any

from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers as s

from . import selectors
from .documents import TITLES
from .enums import LicenceStatus
from .models import Licence, LicenceEvent


class _Bilingual(s.Serializer):
    bn = s.CharField()
    en = s.CharField()


class LicenceEventSerializer(s.ModelSerializer):
    actor_name = s.SerializerMethodField()

    class Meta:
        model = LicenceEvent
        fields = ["id", "type", "at", "reason", "data", "actor_name"]
        read_only_fields = fields

    def get_actor_name(self, obj: LicenceEvent) -> str:
        user = obj.actor
        if user is None:
            return ""
        return str(user.full_name_bn or user.full_name_en or user.email)


class _Base(s.ModelSerializer):
    kind_label = s.SerializerMethodField()
    holder = s.SerializerMethodField()
    subject = s.SerializerMethodField()
    valid_now = s.SerializerMethodField()
    has_pdf = s.SerializerMethodField()

    @extend_schema_field(_Bilingual)
    def get_kind_label(self, obj: Licence) -> dict[str, str]:
        bn, en = TITLES.get(obj.kind, (obj.kind, obj.kind))
        return {"bn": bn, "en": en}

    @extend_schema_field(_Bilingual)
    def get_holder(self, obj: Licence) -> dict[str, str]:
        return selectors.holder_label(obj)

    @extend_schema_field(_Bilingual)
    def get_subject(self, obj: Licence) -> dict[str, str]:
        return selectors.subject_label(obj)

    def get_valid_now(self, obj: Licence) -> bool:
        return selectors.is_valid(obj)

    def get_has_pdf(self, obj: Licence) -> bool:
        return obj.pdf_file_id is not None


_COMMON = [
    "id",
    "kind",
    "kind_label",
    "licence_no",
    "status",
    "status_reason",
    "valid_from",
    "valid_until",
    "issued_at",
    "holder",
    "subject",
    "valid_now",
    "has_pdf",
    "quota_total",
    "quota_used",
]


class LicenceListSerializer(_Base):
    ward_name = s.SerializerMethodField()

    class Meta:
        model = Licence
        fields = [*_COMMON, "ward", "ward_name", "organisation", "holder_person"]
        read_only_fields = fields

    @extend_schema_field(_Bilingual(allow_null=True))
    def get_ward_name(self, obj: Licence) -> dict[str, str] | None:
        if obj.ward is None:
            return None
        return {"bn": obj.ward.name_bn, "en": obj.ward.name_en}


class _PersonSerializer(s.Serializer):
    id = s.UUIDField()
    name_bn = s.CharField()
    name_en = s.CharField()
    mobile = s.CharField()
    email = s.CharField()
    nid = s.CharField()


class _DocumentSerializer(s.Serializer):
    id = s.UUIDField()
    doc_type = s.CharField()
    status = s.CharField()
    file_id = s.UUIDField()
    file_name = s.CharField()
    application_no = s.CharField()


class _PermitSerializer(s.Serializer):
    """The closed learner permit of a DRIVING licence (X6.3, ADR-X54)."""

    id = s.UUIDField()
    licence_no = s.CharField()
    # the same choices as a licence's own status (the enum is overridden in the schema settings)
    status = s.ChoiceField(choices=LicenceStatus.choices)
    status_reason = s.CharField()
    valid_from = s.DateField()
    valid_until = s.DateField(allow_null=True)


class LicenceDetailSerializer(LicenceListSerializer):
    documents = s.SerializerMethodField()
    person = s.SerializerMethodField()
    parent_no = s.SerializerMethodField()
    issued_by_name = s.SerializerMethodField()
    events = LicenceEventSerializer(many=True, read_only=True)
    qr = s.SerializerMethodField()
    source_application_no = s.SerializerMethodField()
    learner_permit = s.SerializerMethodField()

    class Meta:
        model = Licence
        fields = [
            *LicenceListSerializer.Meta.fields,
            "person",
            "parent",
            "parent_no",
            "issued_by_name",
            "source_application",
            "source_application_no",
            "status_changed_at",
            "events",
            "qr",
            "documents",
            "learner_permit",
        ]
        read_only_fields = fields

    @extend_schema_field(_PersonSerializer(allow_null=True))
    def get_person(self, obj: Licence) -> dict[str, Any] | None:
        from apps.core import pii

        p = obj.holder_person
        if p is None:
            return None
        return {
            "id": str(p.pk),
            "name_bn": p.name_bn,
            "name_en": p.name_en,
            "mobile": p.mobile,
            "email": p.email,
            "nid": pii.plain_nid(p),  # staff see it in full (ADR-X01); never in a URL
        }

    def get_parent_no(self, obj: Licence) -> str:
        return obj.parent.licence_no if obj.parent else ""

    def get_issued_by_name(self, obj: Licence) -> str:
        user = obj.issued_by
        return str(user.full_name_bn or user.full_name_en or user.email) if user else ""

    def get_source_application_no(self, obj: Licence) -> str:
        app = obj.source_application
        return str(getattr(app, "application_no", "") or "") if app else ""

    @extend_schema_field(_DocumentSerializer(many=True))
    def get_documents(self, obj: Licence) -> list[dict[str, Any]]:
        request = self.context.get("request")
        organisation = getattr(getattr(request, "user", None), "organisation", None)
        if getattr(organisation, "kind", None) == "MANUFACTURER":
            return []  # a manufacturer never reads DSCC's or the citizens' documents
        return [
            {
                "id": str(d.pk),
                "doc_type": d.doc_type,
                "status": d.status,
                "file_id": str(d.file_id),
                "file_name": d.file.original_name if d.file else "",
                "application_no": d.application.application_no,
            }
            for d in selectors.licence_documents(obj)
        ]

    def get_qr(self, obj: Licence) -> str:
        from .documents import qr_data_uri

        return qr_data_uri(obj)

    @extend_schema_field(_PermitSerializer(allow_null=True))
    def get_learner_permit(self, obj: Licence) -> dict[str, Any] | None:
        """The closed learner permit of a DRIVING licence (X6.3, ADR-X54).

        The permit stays readable after the driving licence is issued: it is shown on the driving
        licence's own page, so an officer reading the licence sees the learner stage it came
        from.
        """
        permit = selectors.learner_permit_of(obj)
        if permit is None:
            return None
        return {
            "id": str(permit.pk),
            "licence_no": permit.licence_no,
            "status": permit.status,
            "status_reason": permit.status_reason,
            "valid_from": permit.valid_from,
            "valid_until": permit.valid_until,
        }


class _RenewalSerializer(s.Serializer):
    can_start = s.BooleanField()
    application_id = s.UUIDField(allow_null=True)
    application_no = s.CharField(allow_blank=True)


class CitizenLicenceSerializer(_Base):
    status_reason = s.SerializerMethodField()
    renewal = s.SerializerMethodField()

    class Meta:
        model = Licence
        fields = (*_COMMON, "renewal")
        read_only_fields = _COMMON

    @extend_schema_field(_RenewalSerializer)
    def get_renewal(self, obj: Licence) -> dict[str, Any]:
        """The open renewal, or whether the holder can start one now (B-074)."""
        from apps.workflow.licence_apps import renewal_offer

        return renewal_offer(obj, timezone.localdate())

    def get_status_reason(self, obj: Licence) -> str:
        """Why the holder's licence is suspended or cancelled (they are told the same)."""
        told = (LicenceStatus.SUSPENDED, LicenceStatus.CANCELLED)
        return obj.status_reason if obj.status in told else ""


class ReasonInput(s.Serializer):
    reason = s.CharField(max_length=300, allow_blank=True)


class FileLinkSerializer(s.Serializer):
    url = s.CharField()
    expires_at = s.DateTimeField()
