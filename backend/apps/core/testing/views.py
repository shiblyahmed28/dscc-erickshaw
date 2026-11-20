from rest_framework import serializers, viewsets

from apps.core.permissions import HasPermission
from apps.iam.scoping import ScopedQuerySetMixin

from .models import ScopedThing


class ThingSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScopedThing
        fields = ["id", "name", "op_zone_id", "ward_id", "office_id"]


class ZoneThingViewSet(ScopedQuerySetMixin, viewsets.ReadOnlyModelViewSet):
    """Scope type OP_ZONE only (``scope_field`` shorthand)."""

    queryset = ScopedThing.objects.order_by("name")
    serializer_class = ThingSerializer
    permission_classes = [HasPermission]
    permission_map = {"list": "page.vehicles", "retrieve": "page.vehicles"}
    scope_field = "op_zone_id"


class FullThingViewSet(ScopedQuerySetMixin, viewsets.ReadOnlyModelViewSet):
    """All three scope types mapped; a related path for OP_ZONE."""

    queryset = ScopedThing.objects.order_by("name")
    serializer_class = ThingSerializer
    permission_classes = [HasPermission]
    permission_map = {"list": "page.vehicles", "retrieve": "page.vehicles"}
    scope_paths = {"OP_ZONE": "op_zone_id", "WARD": "ward_id", "OFFICE": "office_id"}


class OfficeOnlyThingViewSet(ScopedQuerySetMixin, viewsets.ReadOnlyModelViewSet):
    """Only OFFICE is mapped: a zone-scoped user must get nothing (fail closed)."""

    queryset = ScopedThing.objects.order_by("name")
    serializer_class = ThingSerializer
    permission_classes = [HasPermission]
    permission_map = {"list": "page.vehicles", "retrieve": "page.vehicles"}
    scope_paths = {"OFFICE": "office_id"}


class UnmappedThingViewSet(ScopedQuerySetMixin, viewsets.ReadOnlyModelViewSet):
    """No permission_map entry for ``retrieve``: denied."""

    queryset = ScopedThing.objects.order_by("name")
    serializer_class = ThingSerializer
    permission_classes = [HasPermission]
    permission_map = {"list": "page.vehicles"}
    scope_field = "op_zone_id"
