import django_filters as df

from .models import Route, UnlistedArea, Ward


class WardFilter(df.FilterSet):
    zone = df.CharFilter(field_name="op_zone__code")
    admin_zone = df.UUIDFilter(field_name="admin_zone_id")

    class Meta:
        model = Ward
        fields = ["zone", "admin_zone", "is_active"]


class RouteFilter(df.FilterSet):
    zone = df.CharFilter(field_name="op_zone__code")

    class Meta:
        model = Route
        fields = ["zone", "status", "is_active"]


class UnlistedAreaFilter(df.FilterSet):
    ward = df.UUIDFilter(field_name="ward_id")

    class Meta:
        model = UnlistedArea
        fields = ["ward", "status"]
