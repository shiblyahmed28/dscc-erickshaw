from rest_framework import serializers


class HealthSerializer(serializers.Serializer):
    status = serializers.CharField()
    service = serializers.CharField()


class OrganisationSerializer(serializers.Serializer):
    kind = serializers.CharField()
    name_bn = serializers.CharField()
    name_en = serializers.CharField()


class RoleSerializer(serializers.Serializer):
    code = serializers.CharField()
    name_bn = serializers.CharField()
    name_en = serializers.CharField()


class FlagsSerializer(serializers.Serializer):
    can_scan = serializers.BooleanField()
    can_file_case = serializers.BooleanField()
    can_search = serializers.BooleanField()
    can_view_tasks = serializers.BooleanField()


class MobileMeSerializer(serializers.Serializer):
    # text, not a choice field: a second `user_type` enum would rename the web portals' one
    user_type = serializers.CharField(help_text="STAFF or CITIZEN")
    id = serializers.UUIDField()
    name_bn = serializers.CharField(allow_blank=True)
    name_en = serializers.CharField(allow_blank=True)
    designation_bn = serializers.CharField(allow_blank=True)
    designation_en = serializers.CharField(allow_blank=True)
    organisation = OrganisationSerializer(allow_null=True)
    roles = RoleSerializer(many=True)
    flags = FlagsSerializer()


class ScanInputSerializer(serializers.Serializer):
    qr = serializers.CharField(max_length=500, help_text="The QR's text, or its token")


class StatusSerializer(serializers.Serializer):
    code = serializers.CharField()
    label_bn = serializers.CharField()
    label_en = serializers.CharField()
    colour = serializers.CharField(help_text="green, amber, red, grey or blue")


class ScanSummarySerializer(serializers.Serializer):
    title_bn = serializers.CharField()
    title_en = serializers.CharField()
    subtitle_bn = serializers.CharField(allow_blank=True)
    subtitle_en = serializers.CharField(allow_blank=True)
    status = StatusSerializer(allow_null=True)


class ScanResultSerializer(serializers.Serializer):
    target_type = serializers.CharField(help_text="VEHICLE, OWNER or LICENCE")
    target_id = serializers.UUIDField()
    summary = ScanSummarySerializer()


class AlertSerializer(serializers.Serializer):
    level = serializers.CharField(help_text="red or amber")
    text_bn = serializers.CharField()
    text_en = serializers.CharField()


class LinkSerializer(serializers.Serializer):
    type = serializers.CharField(help_text="vehicle, person or licence")
    id = serializers.UUIDField()


class RowSerializer(serializers.Serializer):
    label_bn = serializers.CharField()
    label_en = serializers.CharField()
    value_bn = serializers.CharField()
    value_en = serializers.CharField()
    link = LinkSerializer(required=False)


class SectionSerializer(serializers.Serializer):
    key = serializers.CharField()
    title_bn = serializers.CharField()
    title_en = serializers.CharField()
    rows = RowSerializer(many=True)


class ProfileActionsSerializer(serializers.Serializer):
    file_case = serializers.BooleanField()


class ProfileSerializer(serializers.Serializer):
    type = serializers.CharField()
    id = serializers.UUIDField()
    title_bn = serializers.CharField()
    title_en = serializers.CharField()
    subtitle_bn = serializers.CharField(allow_blank=True)
    subtitle_en = serializers.CharField(allow_blank=True)
    photo_file_id = serializers.UUIDField(allow_null=True)
    status = StatusSerializer(allow_null=True)
    alerts = AlertSerializer(many=True)
    sections = SectionSerializer(many=True)
    actions = ProfileActionsSerializer()
