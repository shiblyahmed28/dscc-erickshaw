"""Reports API shapes: the query parameters (the answers are plain documented dictionaries)."""

from typing import Any

from django.utils import timezone
from rest_framework import serializers as s

from apps.core.messages import MESSAGES, message_pair
from apps.core.modules import MODULE_CODES

from .enums import DatasetKind, ExportFormat, ExportStatus
from .filters import PERIODS
from .selectors import DRILLDOWNS, METRICS


class FilterParams(s.Serializer[Any]):
    op_zone = s.CharField(required=False, help_text="zone id(s), comma separated or repeated")
    ward = s.CharField(required=False, help_text="ward id(s), comma separated or repeated")
    capacity = s.ChoiceField(choices=["2", "4"], required=False)
    period = s.ChoiceField(choices=list(PERIODS), required=False, default="today")
    from_ = s.DateField(required=False)
    to = s.DateField(required=False)
    # X8.1: the module and the status narrow the rows of a report
    module = s.ChoiceField(choices=list(MODULE_CODES), required=False)
    status = s.CharField(required=False, help_text="the row's own status")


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
            "model_status",
            "module",
        }
        invalid_filters = sorted(set(attrs.get("filters", {})) - allowed_filters)
        if invalid_filters:
            raise s.ValidationError(
                {"filters": f"Unsupported filters: {', '.join(invalid_filters)}"}
            )
        if dataset:
            from .datasets import unsupported_filters

            ignored = unsupported_filters(dataset, attrs.get("filters", {}))
            if ignored:
                raise s.ValidationError(
                    {"filters": f"This dataset cannot be filtered by: {', '.join(ignored)}"}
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
    truncated = s.BooleanField(read_only=True)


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
    # X8.1: the pre-built report this export is of (empty for a saved definition).
    report_key = s.CharField(read_only=True, allow_blank=True)
    format = s.CharField(read_only=True)
    status = s.SerializerMethodField()
    expires_at = s.DateTimeField(read_only=True)
    error = s.CharField(read_only=True, allow_blank=True)  # a message code, never internal text
    error_bn = s.SerializerMethodField()
    error_en = s.SerializerMethodField()
    created_by = s.UUIDField(source="created_by_id", read_only=True)
    created_at = s.DateTimeField(read_only=True)
    file_id = s.UUIDField(read_only=True, allow_null=True)
    download_url = s.CharField(read_only=True, allow_null=True)

    def get_status(self, obj: Any) -> str:
        """PENDING, READY, FAILED, or EXPIRED once a ready file's time is over."""
        if obj.status == ExportStatus.READY and (
            obj.expires_at <= timezone.now() or obj.file_id is None
        ):
            return "EXPIRED"
        return str(obj.status)

    def _message(self, obj: Any, index: int) -> str:
        if not obj.error:
            return ""
        return message_pair(obj.error if obj.error in MESSAGES else "REPORT_EXPORT_FAILED")[index]

    def get_error_bn(self, obj: Any) -> str:
        return self._message(obj, 0)

    def get_error_en(self, obj: Any) -> str:
        return self._message(obj, 1)


class DownloadLinkSerializer(s.Serializer[Any]):
    download_url = s.CharField()
    expires_at = s.DateTimeField()


# ------------------------------------------------------------------ the thirteen fixed reports


class FixedReportCatalogEntrySerializer(s.Serializer[Any]):
    """One entry of the pre-built report list."""

    key = s.CharField()
    number = s.IntegerField()
    title_bn = s.CharField()
    title_en = s.CharField()
    description_bn = s.CharField()
    description_en = s.CharField()
    permissions = s.ListField(child=s.CharField())
    filters = s.ListField(child=s.CharField())
    columns = s.ListField(child=s.CharField())
    export_formats = s.ListField(child=s.CharField())


class FixedReportCatalogSerializer(s.Serializer[Any]):
    reports = FixedReportCatalogEntrySerializer(many=True)


class FixedReportSerializer(s.Serializer[Any]):
    """The run of one pre-built report."""

    key = s.CharField()
    title_bn = s.CharField()
    title_en = s.CharField()
    columns = s.ListField(child=s.CharField())
    rows = s.ListField(child=s.DictField())
    totals = s.DictField()
    filters = s.DictField()
    value_labels = s.DictField(help_text="{code: [bn, en]} of the codes in the rows")
    column_labels = s.DictField(help_text="{column or total: [bn, en]}, the words of the export")


class FixedExportInputSerializer(s.Serializer[Any]):
    """X8.1: queue an export of a pre-built report — the format and the filters."""

    format = s.ChoiceField(choices=ExportFormat.choices)
    filters = s.DictField(required=False, default=dict)


__all__ = [
    "DRILLDOWNS",
    "DatasetSerializer",
    "ExportInputSerializer",
    "ExportSerializer",
    "FilterParams",
    "FixedExportInputSerializer",
    "FixedReportCatalogSerializer",
    "FixedReportSerializer",
    "ReportDefinitionInputSerializer",
    "ReportDefinitionSerializer",
    "ReportRunSerializer",
    "TrendParams",
]
