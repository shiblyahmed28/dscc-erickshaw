"""Reports API shapes: the query parameters (the answers are plain documented dictionaries)."""

from typing import Any

from rest_framework import serializers as s

from .enums import DatasetKind, ExportFormat
from .filters import PERIODS
from .selectors import DRILLDOWNS, METRICS


class FilterParams(s.Serializer[Any]):
    op_zone = s.CharField(required=False, help_text="zone id(s), comma separated or repeated")
    ward = s.CharField(required=False, help_text="ward id(s), comma separated or repeated")
    capacity = s.ChoiceField(choices=["2", "4"], required=False)
    period = s.ChoiceField(choices=list(PERIODS), required=False, default="today")
    from_ = s.DateField(required=False)
    to = s.DateField(required=False)


class TrendParams(FilterParams):
    metric = s.ChoiceField(choices=list(METRICS))
    group = s.ChoiceField(choices=["day", "month"], required=False, default="day")


# ------------------------------------------------------------------ saved report defs (W11.1)


class ReportDefinitionInputSerializer(s.Serializer[Any]):
    name_bn = s.CharField(max_length=150)
    name_en = s.CharField(max_length=150)
    dataset = s.ChoiceField(choices=DatasetKind.choices)
    columns = s.ListField(child=s.CharField(), required=False, allow_empty=True)
    filters = s.DictField(required=False, default=dict)
    period = s.DictField(required=False, default=dict)


class ReportDefinitionSerializer(s.Serializer[Any]):
    id = s.UUIDField()
    name_bn = s.CharField()
    name_en = s.CharField()
    dataset = s.CharField()
    columns = s.ListField(child=s.CharField())
    filters = s.DictField()
    period = s.DictField()
    created_by = s.UUIDField(source="created_by_id", read_only=True)
    organisation = s.UUIDField(source="organisation_id", read_only=True)
    is_shared = s.BooleanField()
    created_at = s.DateTimeField(read_only=True)


class ReportRunSerializer(s.Serializer[Any]):
    dataset = s.CharField(read_only=True)
    columns = s.ListField(child=s.CharField(), read_only=True)
    rows = s.ListField(child=s.DictField(), read_only=True)


# ------------------------------------------------------------------ exports (W11.1)


class ExportInputSerializer(s.Serializer[Any]):
    definition_id = s.UUIDField()
    format = s.ChoiceField(choices=ExportFormat.choices)


class ExportSerializer(s.Serializer[Any]):
    id = s.UUIDField(read_only=True)
    definition_id = s.UUIDField(read_only=True)
    format = s.CharField(read_only=True)
    status = s.CharField(read_only=True)
    expires_at = s.DateTimeField(read_only=True)
    error = s.CharField(read_only=True, allow_blank=True)
    created_by = s.UUIDField(source="created_by_id", read_only=True)
    created_at = s.DateTimeField(read_only=True)
    file_id = s.UUIDField(read_only=True, allow_null=True)
    download_url = s.CharField(read_only=True, allow_null=True)


__all__ = [
    "DRILLDOWNS",
    "ExportInputSerializer",
    "ExportSerializer",
    "FilterParams",
    "ReportDefinitionInputSerializer",
    "ReportDefinitionSerializer",
    "ReportRunSerializer",
    "TrendParams",
]
