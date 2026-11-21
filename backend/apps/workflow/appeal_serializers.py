"""Appeal API shapes (officer inbox, counter filing; the citizen has its own in ``citizen``)."""

from typing import Any

from rest_framework import serializers as s

from . import appeals, letters
from .models import Appeal


class AppealSerializer(s.ModelSerializer[Appeal]):
    application_id = s.UUIDField(read_only=True)
    application_no = s.CharField(source="application.application_no", read_only=True)
    application_type = s.CharField(source="application.type", read_only=True)
    owner_name = s.SerializerMethodField()
    reason_bn = s.CharField(source="application.decision_reason_bn", read_only=True)
    reason_en = s.CharField(source="application.decision_reason_en", read_only=True)
    rejected_by_name = s.SerializerMethodField()
    decided_by_name = s.SerializerMethodField()
    can_decide = s.SerializerMethodField()
    has_letter = s.SerializerMethodField()
    appeal_deadline = s.SerializerMethodField()

    class Meta:
        model = Appeal
        fields = [
            "id",
            "appeal_no",
            "application_id",
            "application_no",
            "application_type",
            "owner_name",
            "reason_bn",
            "reason_en",
            "grounds",
            "file_ids",
            "filed_on",
            "deadline_on",
            "appeal_deadline",
            "rejected_by_name",
            "decision",
            "decision_note",
            "decided_by_name",
            "decided_at",
            "can_decide",
            "has_letter",
            "created_at",
        ]

    def _user(self) -> Any:
        return getattr(self.context.get("request"), "user", None)

    def get_owner_name(self, obj: Appeal) -> dict[str, str]:
        p = obj.filed_by_person
        return {"bn": p.name_bn if p else "", "en": p.name_en if p else ""}

    def get_rejected_by_name(self, obj: Appeal) -> dict[str, str] | None:
        u = obj.rejected_by
        return {"bn": u.full_name_bn, "en": u.full_name_en} if u else None

    def get_decided_by_name(self, obj: Appeal) -> dict[str, str] | None:
        u = obj.decided_by
        return {"bn": u.full_name_bn, "en": u.full_name_en} if u else None

    def get_can_decide(self, obj: Appeal) -> bool:
        user = self._user()
        return bool(user and not obj.decision and appeals.can_decide(user, obj))

    def get_has_letter(self, obj: Appeal) -> bool:
        return obj.letter_file_id is not None

    def get_appeal_deadline(self, obj: Appeal) -> Any:
        return letters.appeal_deadline(obj.application) if obj.application else obj.deadline_on


class DecideSerializer(s.Serializer[None]):
    decision = s.ChoiceField(choices=["UPHELD", "OVERTURNED"])
    note = s.CharField(max_length=2000)


class FileAppealSerializer(s.Serializer[None]):
    grounds = s.CharField(max_length=3000)
    file_ids = s.ListField(child=s.UUIDField(), required=False, default=list, max_length=5)
