"""Serializers of the tags API (X13.1)."""

from rest_framework import serializers

from .enums import TagKind
from .models import Tag, TagBatch, TagEvent


class TagBatchSerializer(serializers.ModelSerializer[TagBatch]):
    tag_count = serializers.IntegerField(read_only=True, default=0)
    personalised_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = TagBatch
        fields = [
            "id",
            "batch_no",
            "kind",
            "supplier",
            "key_id",
            "quantity",
            "status",
            "simulated",
            "note",
            "exported_at",
            "received_at",
            "tag_count",
            "personalised_count",
            "created_at",
        ]
        read_only_fields = fields


class TagBatchInput(serializers.Serializer[None]):
    kind = serializers.ChoiceField(choices=TagKind.choices)
    supplier = serializers.CharField(max_length=60)
    key_id = serializers.CharField(max_length=40)
    quantity = serializers.IntegerField(min_value=1, max_value=100000, required=False)
    uids = serializers.ListField(
        child=serializers.CharField(max_length=60), required=False, max_length=100000
    )
    note = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")


class TagManifestInput(serializers.Serializer[None]):
    file = serializers.FileField()


class TagRecordSerializer(serializers.ModelSerializer[Tag]):
    batch_no = serializers.CharField(source="batch.batch_no", read_only=True)
    simulated = serializers.BooleanField(source="batch.simulated", read_only=True)

    class Meta:
        model = Tag
        fields = [
            "id",
            "uid",
            "epc",
            "kind",
            "status",
            "batch",
            "batch_no",
            "simulated",
            "last_counter",
            "tamper_state",
            "bound_type",
            "bound_id",
            "bound_at",
            "last_seen_at",
            "created_at",
        ]
        read_only_fields = fields


class TagReasonInput(serializers.Serializer[None]):
    reason = serializers.CharField(max_length=300)


class TagEventSerializer(serializers.ModelSerializer[TagEvent]):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = TagEvent
        fields = [
            "id",
            "tag",
            "uid",
            "type",
            "source",
            "actor_name",
            "at",
            "place",
            "reason",
            "authentic",
            "counter",
            "tamper",
            "flags",
            "context",
            "data",
        ]
        read_only_fields = fields

    def get_actor_name(self, obj: TagEvent) -> str:
        actor = obj.actor
        return (actor.full_name_en or actor.full_name_bn or actor.email) if actor else ""


class TagContextInput(serializers.Serializer[None]):
    chassis_id = serializers.UUIDField(required=False)
    plate_id = serializers.UUIDField(required=False)
    body_id = serializers.UUIDField(required=False)
    place = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")


class TagVerifyNfcInput(TagContextInput):
    url = serializers.CharField(max_length=400)


class TagVerifyUhfInput(TagContextInput):
    tid = serializers.CharField(max_length=60, required=False, allow_blank=True, default="")
    epc = serializers.CharField(max_length=60, required=False, allow_blank=True, default="")
    challenge = serializers.RegexField(r"^[0-9a-fA-F]{20}$", required=False)
    response = serializers.RegexField(r"^[0-9a-fA-F]{32}$", required=False)
    reader = serializers.CharField(max_length=60, required=False, allow_blank=True, default="")


class TagCheckSerializer(serializers.Serializer[None]):
    outcome = serializers.CharField()
    ok = serializers.BooleanField()
    reason = serializers.CharField(allow_blank=True)
    kind = serializers.CharField(allow_blank=True)
    uid = serializers.CharField(allow_blank=True)
    tag_id = serializers.CharField(allow_null=True)
    tag_status = serializers.CharField(allow_null=True)
    authentic = serializers.BooleanField()
    counter = serializers.IntegerField(allow_null=True)
    counter_ok = serializers.BooleanField()
    tamper = serializers.CharField()
    bound_type = serializers.CharField(allow_blank=True)
    bound_id = serializers.CharField(allow_null=True)
    match = serializers.CharField()
    flags = serializers.ListField(child=serializers.CharField())
    blocked = serializers.BooleanField()
    event_id = serializers.CharField(allow_null=True)


class TagOptionsSerializer(serializers.Serializer[None]):
    kinds = serializers.ListField(child=serializers.CharField())
    key_ids = serializers.ListField(child=serializers.CharField())
    suppliers = serializers.ListField(child=serializers.CharField())
    keys_configured = serializers.BooleanField()
    simulator = serializers.BooleanField()
