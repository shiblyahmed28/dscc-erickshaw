"""Reports API shapes: the query parameters (the answers are plain documented dictionaries)."""

from typing import Any

from rest_framework import serializers as s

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


__all__ = ["DRILLDOWNS", "FilterParams", "TrendParams"]
