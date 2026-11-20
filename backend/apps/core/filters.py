"""Filters for core list endpoints."""

import contextlib
import uuid

import django_filters
from django.db.models import Q, QuerySet

from .enums import AuditAction
from .models import AuditLog


class AuditLogFilter(django_filters.FilterSet):
    entity = django_filters.CharFilter(field_name="entity", lookup_expr="exact")
    entity_id = django_filters.CharFilter(field_name="entity_id", lookup_expr="exact")
    action = django_filters.ChoiceFilter(choices=AuditAction.choices)
    actor = django_filters.CharFilter(
        method="filter_actor", help_text="user id or part of the email"
    )
    date_from = django_filters.DateFilter(field_name="at", lookup_expr="date__gte")
    date_to = django_filters.DateFilter(field_name="at", lookup_expr="date__lte")

    class Meta:
        model = AuditLog
        fields = ["entity", "entity_id", "action", "actor", "date_from", "date_to"]

    def filter_actor(
        self, queryset: QuerySet[AuditLog], name: str, value: str
    ) -> QuerySet[AuditLog]:
        query = Q(actor_user__email__icontains=value)
        with contextlib.suppress(ValueError):  # not a UUID: the email match above is enough
            query |= Q(actor_user_id=uuid.UUID(value))
        return queryset.filter(query)
