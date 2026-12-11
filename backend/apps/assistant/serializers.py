from rest_framework import serializers

from .reply import Reply


class MessageInputSerializer(serializers.Serializer[None]):
    message = serializers.CharField(max_length=300, trim_whitespace=True)
    lang = serializers.ChoiceField(choices=["bn", "en"], required=False, allow_null=True)


class LinkSerializer(serializers.Serializer[None]):
    label = serializers.CharField()  # type: ignore[assignment]  # a field named like Field.label
    path = serializers.CharField()


class ReplySerializer(serializers.Serializer[Reply]):
    text = serializers.CharField()
    quick_replies = serializers.ListField(child=serializers.CharField())
    links = LinkSerializer(many=True)
    intent = serializers.CharField()
    confidence = serializers.IntegerField()
    lang = serializers.CharField()


class QuestionRowSerializer(serializers.Serializer[None]):
    text = serializers.CharField()
    lang = serializers.CharField()
    count = serializers.IntegerField()


class LogReportSerializer(serializers.Serializer[None]):
    total = serializers.IntegerField()
    unanswered = serializers.IntegerField()
    answered_percent = serializers.FloatField(allow_null=True)
    questions = QuestionRowSerializer(many=True)
    by_intent = serializers.DictField(child=serializers.IntegerField())
