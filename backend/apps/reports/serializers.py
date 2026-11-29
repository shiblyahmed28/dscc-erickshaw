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

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        dataset = attrs.get("dataset") or self.context.get("dataset")
        columns = attrs.get("columns")
        if dataset and columns is not None:
            from .datasets import column_ids

            invalid = sorted(set(columns) - set(column_ids(dataset)))
            if invalid:
                raise s.ValidationError({"columns": f"Unknown columns: {', '.join(invalid)}"})
        allowed_filters = {
            "op_zone",
            "ward",
            "capacity",
            "period",
            "from",
            "to",
            "start",
            "end",
            "status",
        }
        invalid_filters = sorted(set(attrs.get("filters", {})) - allowed_filters)
        if invalid_filters:
            raise s.ValidationError(
                {"filters": f"Unsupported filters: {', '.join(invalid_filters)}"}
            )
        allowed_period = {"period", "from", "to", "start", "end"}
        invalid_period = sorted(set(attrs.get("period", {})) - allowed_period)
        if invalid_period:
            raise s.ValidationError(
                {"period": f"Unsupported period fields: {', '.join(invalid_period)}"}
            )
        try:
            from .datasets import _definition_filters

            _definition_filters(
                {
                    "filters": attrs.get("filters", {}),
                    "period": attrs.get("period", {}),
                }
            )
        except (TypeError, ValueError) as exc:
            raise s.ValidationError(
                {"period": f"Invalid saved report period/filter: {exc}"}
            ) from exc
        return attrs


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
    totals = s.DictField(read_only=True)


class DatasetColumnSerializer(s.Serializer[Any]):
    id = s.CharField()
    label_bn = s.CharField()
    label_en = s.CharField()


class DatasetSerializer(s.Serializer[Any]):
    id = s.CharField()
    label_bn = s.CharField()
    label_en = s.CharField()
    columns = DatasetColumnSerializer(many=True)


# ------------------------------------------------------------------ exports (W11.1)


class ExportInputSerializer(s.Serializer[Any]):
    definition_id = s.UUIDField()
    format = s.ChoiceField(choices=ExportFormat.choices)


class ExportSerializer(s.Serializer[Any]):
    id = s.UUIDField(read_only=True)
    definition_id = s.UUIDField(read_only=True, allow_null=True)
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
    "DatasetSerializer",
    "ExportInputSerializer",
    "ExportSerializer",
    "FilterParams",
    "ReportDefinitionInputSerializer",
    "ReportDefinitionSerializer",
    "ReportRunSerializer",
    "TrendParams",
]
