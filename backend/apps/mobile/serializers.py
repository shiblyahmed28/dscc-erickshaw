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
