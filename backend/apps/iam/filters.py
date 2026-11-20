from typing import Any

import django_filters as df
from django.db.models import Q, QuerySet

from .enums import LoginResult
from .models import LoginEvent, User


class UserFilter(df.FilterSet):
    role = df.UUIDFilter(method="filter_role")
    office = df.UUIDFilter(field_name="posting_office_id")
    is_active = df.BooleanFilter()

    class Meta:
        model = User
        fields = ["role", "office", "is_active"]

    def filter_role(self, qs: QuerySet[User], name: str, value: Any) -> QuerySet[User]:
        return qs.filter(role_assignments__role_id=value).distinct()


class LoginEventFilter(df.FilterSet):
    user = df.UUIDFilter(field_name="user_id")
    result = df.ChoiceFilter(choices=LoginResult.choices)
    date_from = df.DateFilter(field_name="at", lookup_expr="date__gte")
    date_to = df.DateFilter(field_name="at", lookup_expr="date__lte")
    email = df.CharFilter(method="filter_email")

    class Meta:
        model = LoginEvent
        fields = ["user", "result", "date_from", "date_to", "email"]

    def filter_email(self, qs: QuerySet[LoginEvent], name: str, value: str) -> QuerySet[LoginEvent]:
        return qs.filter(Q(user__email__icontains=value))
