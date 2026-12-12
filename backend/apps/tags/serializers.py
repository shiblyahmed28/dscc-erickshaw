"""Serializers of the tags API (X13.1)."""

from rest_framework import serializers

from .enums import TagKind
from .models import (
    ChipAllocation,
    ChipAllocationLine,
    ChipReplacement,
    PlateOrder,
    Reader,
    Tag,
    TagBatch,
    TagEvent,
    WatchEvent,
)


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
    tid = serializers.CharField(max_length=48, required=False, allow_blank=True, default="")
    epc = serializers.CharField(max_length=48, required=False, allow_blank=True, default="")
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


# ---------------------------------------------------------------- X13.2: chassis chips


class TagAllocationLineSerializer(serializers.ModelSerializer[ChipAllocationLine]):
    uid = serializers.CharField(source="tag.uid", read_only=True)
    tag_id = serializers.UUIDField(read_only=True)
    tag_status = serializers.CharField(source="tag.status", read_only=True)
    install_photo_id = serializers.UUIDField(read_only=True)
    replacement_open = serializers.BooleanField(read_only=True, default=False)

    class Meta:
        model = ChipAllocationLine
        fields = [
            "id",
            "tag_id",
            "uid",
            "tag_status",
            "chassis_no",
            "installed_at",
            "install_photo_id",
            "replacement_open",
        ]
        read_only_fields = fields


class TagAllocationSerializer(serializers.ModelSerializer[ChipAllocation]):
    manufacturer_name = serializers.SerializerMethodField()
    model_name = serializers.CharField(
        source="approved_model.model_name", default="", read_only=True
    )
    installed_count = serializers.IntegerField(read_only=True, default=0)
    has_pdf = serializers.SerializerMethodField()
    lines = TagAllocationLineSerializer(many=True, read_only=True)

    class Meta:
        model = ChipAllocation
        fields = [
            "id",
            "allocation_no",
            "manufacturer",
            "manufacturer_name",
            "approved_model",
            "model_name",
            "quantity",
            "numbers_by_dscc",
            "status",
            "note",
            "handed_over_at",
            "received_at",
            "installed_count",
            "has_pdf",
            "created_at",
            "lines",
        ]
        read_only_fields = fields  # a response only: every field is then always present

    def get_manufacturer_name(self, obj: ChipAllocation) -> dict[str, str]:
        return {"bn": obj.manufacturer.name_bn, "en": obj.manufacturer.name_en}

    def get_has_pdf(self, obj: ChipAllocation) -> bool:
        return obj.pdf_file_id is not None


class TagAllocationListSerializer(TagAllocationSerializer):
    """The list leaves out the lines (a detail call has them)."""

    class Meta(TagAllocationSerializer.Meta):
        fields = [f for f in TagAllocationSerializer.Meta.fields if f != "lines"]


class TagAllocationInput(serializers.Serializer[None]):
    manufacturer = serializers.UUIDField()
    approved_model = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1, max_value=5000)
    note = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")


class TagChipInstallInput(serializers.Serializer[None]):
    url = serializers.CharField(max_length=400)
    chassis_no = serializers.CharField(max_length=50, required=False, allow_blank=True, default="")
    photo = serializers.UUIDField()


class TagReplacementSerializer(serializers.ModelSerializer[ChipReplacement]):
    old_uid = serializers.CharField(source="old_tag.uid", read_only=True)
    new_uid = serializers.CharField(source="new_tag.uid", default="", read_only=True)
    chassis_no = serializers.CharField(source="line.chassis_no", read_only=True)
    allocation_no = serializers.CharField(source="line.allocation.allocation_no", read_only=True)
    manufacturer_name = serializers.SerializerMethodField()

    class Meta:
        model = ChipReplacement
        fields = [
            "id",
            "allocation_no",
            "manufacturer_name",
            "chassis_no",
            "old_uid",
            "new_uid",
            "reason",
            "status",
            "decided_at",
            "decision_note",
            "created_at",
        ]
        read_only_fields = fields

    def get_manufacturer_name(self, obj: ChipReplacement) -> dict[str, str]:
        maker = obj.line.allocation.manufacturer
        return {"bn": maker.name_bn, "en": maker.name_en}


class TagReplacementRequestInput(serializers.Serializer[None]):
    line = serializers.UUIDField()
    reason = serializers.CharField(max_length=300)


class TagReplacementDecisionInput(serializers.Serializer[None]):
    approve = serializers.BooleanField()
    note = serializers.CharField(max_length=300)


class TagSimulatorInput(serializers.Serializer[None]):
    """The development simulator (X13.2; refused unless ``TAG_SIMULATOR_ENABLED``)."""

    action = serializers.ChoiceField(choices=["batch", "tap", "install"])
    quantity = serializers.IntegerField(min_value=1, max_value=50, required=False, default=3)
    tag = serializers.UUIDField(required=False)
    chassis = serializers.UUIDField(required=False)
    bad = serializers.CharField(max_length=20, required=False, allow_blank=True, default="")


class TagUrlInput(serializers.Serializer[None]):
    url = serializers.CharField(max_length=400)


class TagChipCheckSerializer(serializers.Serializer[None]):
    """What an officer gets back from a chip check on an inspection or a vehicle."""

    outcome = serializers.CharField()
    ok = serializers.BooleanField()
    reason = serializers.CharField(allow_blank=True)
    reason_text = serializers.DictField(child=serializers.CharField())
    uid = serializers.CharField(allow_blank=True)
    counter = serializers.IntegerField(allow_null=True)
    tamper = serializers.CharField()
    match = serializers.CharField()
    flags = serializers.ListField(child=serializers.CharField())
    blocked = serializers.BooleanField()
    retry = serializers.BooleanField()
    recorded = serializers.BooleanField()


# ---------------------------------------------------------------- X13.3: smart plates


class TagPlateOrderSerializer(serializers.ModelSerializer[PlateOrder]):
    registration_no = serializers.CharField(source="registration.registration_no")
    plate_no_bn = serializers.CharField(source="registration.plate_no_bn")
    registration_id = serializers.UUIDField()
    nfc_uid = serializers.CharField(source="nfc_tag.uid")
    uhf_uid = serializers.CharField(source="uhf_tag.uid")
    uhf_epc = serializers.SerializerMethodField()
    body_uid = serializers.SerializerMethodField()
    fit_level = serializers.SerializerMethodField()
    has_print = serializers.SerializerMethodField()

    class Meta:
        model = PlateOrder
        fields = [
            "id",
            "order_no",
            "registration_id",
            "registration_no",
            "plate_no_bn",
            "kind",
            "status",
            "nfc_uid",
            "uhf_uid",
            "uhf_epc",
            "body_uid",
            "bound_at",
            "fitted_at",
            "fit_level",
            "has_print",
            "created_at",
        ]
        read_only_fields = fields

    def get_uhf_epc(self, obj: PlateOrder) -> str:
        return obj.uhf_tag.epc or ""

    def get_body_uid(self, obj: PlateOrder) -> str:
        return obj.body_tag.uid if obj.body_tag else ""

    def get_fit_level(self, obj: PlateOrder) -> str:
        return str((obj.fit_check or {}).get("level", ""))

    def get_has_print(self, obj: PlateOrder) -> bool:
        return obj.print_file_id is not None


class TagPlateOrderInput(serializers.Serializer[None]):
    registration_no = serializers.CharField(max_length=40)


class TagUhfReadInput(serializers.Serializer[None]):
    tid = serializers.CharField(max_length=48, required=False, allow_blank=True, default="")
    epc = serializers.CharField(max_length=48, required=False, allow_blank=True, default="")
    challenge = serializers.RegexField(r"^[0-9a-fA-F]{20}$", required=False)
    response = serializers.RegexField(r"^[0-9a-fA-F]{32}$", required=False)


class TagPlateBindInput(serializers.Serializer[None]):
    qr = serializers.CharField(max_length=400)
    nfc_url = serializers.CharField(max_length=400)
    uhf = TagUhfReadInput()
    body = TagUhfReadInput(required=False)


class TagPlateFitInput(serializers.Serializer[None]):
    qr = serializers.CharField(max_length=400)
    nfc_url = serializers.CharField(max_length=400)
    chassis_url = serializers.CharField(
        max_length=400, required=False, allow_blank=True, default=""
    )
    photo = serializers.UUIDField()


class TagPlateCheckInput(serializers.Serializer[None]):
    qr = serializers.CharField(max_length=400)
    nfc_url = serializers.CharField(max_length=400, required=False, allow_blank=True, default="")
    chassis_url = serializers.CharField(
        max_length=400, required=False, allow_blank=True, default=""
    )


class TagPlateCheckSerializer(serializers.Serializer[None]):
    """What a plate check says: the level reached and, for a leg that failed, the reason in words
    (staff only; a citizen never gets this endpoint)."""

    level = serializers.CharField()
    rfid_checked = serializers.BooleanField()
    ok = serializers.BooleanField()
    reason = serializers.CharField(allow_blank=True)
    reason_text = serializers.DictField(child=serializers.CharField(allow_blank=True))
    retry = serializers.BooleanField()
    smart = serializers.BooleanField()
    old_plate = serializers.BooleanField()
    chip_required = serializers.BooleanField()
    registration = serializers.DictField(allow_null=True)
    legs = serializers.DictField()


class TagOldPlateSerializer(serializers.Serializer[None]):
    id = serializers.UUIDField()
    registration_no = serializers.CharField()
    plate_no_bn = serializers.CharField()
    first_registered_on = serializers.DateField()
    valid_until = serializers.DateField()
    owner_name = serializers.CharField()
    zone = serializers.CharField()
    due = serializers.BooleanField()


# ---------------------------------------------------------------- X13.4: readers and watch


class TagReaderSerializer(serializers.ModelSerializer[Reader]):
    """A reader. The credential is never part of it."""

    organisation_name = serializers.SerializerMethodField()
    police_division_name = serializers.SerializerMethodField()

    class Meta:
        model = Reader
        fields = [
            "id",
            "code",
            "name",
            "kind",
            "adapter",
            "organisation",
            "organisation_name",
            "police_division",
            "police_division_name",
            "ward",
            "latitude",
            "longitude",
            "status",
            "last_seen_at",
            "credential_rotated_at",
            "note",
            "created_at",
        ]
        read_only_fields = fields

    def get_organisation_name(self, obj: Reader) -> dict[str, str]:
        return {"bn": obj.organisation.name_bn, "en": obj.organisation.name_en}

    def get_police_division_name(self, obj: Reader) -> dict[str, str] | None:
        d = obj.police_division
        return {"bn": d.name_bn, "en": d.name_en} if d else None


class TagReaderInput(serializers.Serializer[None]):
    code = serializers.CharField(max_length=40)
    name = serializers.CharField(max_length=120)
    kind = serializers.ChoiceField(choices=["HANDHELD", "FIXED"])
    organisation = serializers.UUIDField(required=False, allow_null=True)
    police_division = serializers.UUIDField(required=False, allow_null=True)
    ward = serializers.UUIDField(required=False, allow_null=True)
    latitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, required=False, allow_null=True
    )
    longitude = serializers.DecimalField(
        max_digits=9, decimal_places=6, required=False, allow_null=True
    )
    note = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")


class TagReaderCredentialSerializer(serializers.Serializer[None]):
    """The one answer that carries a credential: sent once, with ``Cache-Control: no-store``."""

    reader = TagReaderSerializer()
    credential = serializers.CharField()


class TagWatchEventSerializer(serializers.ModelSerializer[WatchEvent]):
    registration_no = serializers.CharField(source="registration.registration_no", default="")
    plate_no_bn = serializers.CharField(source="registration.plate_no_bn", default="")
    vehicle_id = serializers.UUIDField(source="registration.vehicle_id", default=None)
    tag_uid = serializers.CharField(source="tag.uid", default="")
    reader_code = serializers.CharField(source="reader.code")
    reader_name = serializers.CharField(source="reader.name")
    zone_code = serializers.CharField(source="zone.code", default="")
    acted_by_name = serializers.SerializerMethodField()
    latitude = serializers.FloatField(allow_null=True)
    longitude = serializers.FloatField(allow_null=True)

    class Meta:
        model = WatchEvent
        fields = [
            "id",
            "rule",
            "status",
            "registration_no",
            "plate_no_bn",
            "vehicle_id",
            "tag_uid",
            "uid",
            "reader_code",
            "reader_name",
            "zone_code",
            "latitude",
            "longitude",
            "first_seen_at",
            "last_seen_at",
            "read_count",
            "authentic",
            "detail",
            "acted_by_name",
            "acted_at",
            "note",
        ]
        read_only_fields = fields

    def get_acted_by_name(self, obj: WatchEvent) -> str:
        who = obj.acted_by
        return (who.full_name_en or who.full_name_bn or who.email) if who else ""


class TagWatchNoteInput(serializers.Serializer[None]):
    note = serializers.CharField(max_length=300, required=False, allow_blank=True, default="")


class TagWatchCaseSerializer(serializers.Serializer[None]):
    """What the case-filing page needs to open with this vehicle already chosen."""

    subject_type = serializers.CharField()
    subject_id = serializers.UUIDField()
    place = serializers.CharField(allow_blank=True)
    police_division = serializers.UUIDField(allow_null=True)


class TagReadResultSerializer(serializers.Serializer[None]):
    """What a reader gets back: counts only, never a reason."""

    received = serializers.IntegerField()
    stored = serializers.IntegerField()
    duplicates = serializers.IntegerField()
    hits = serializers.IntegerField()
